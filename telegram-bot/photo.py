#!/usr/bin/env python3
"""
照片机器人(第二个 Telegram 机器人,只收照片):把扒到的照片发过去 → 存进图库 `images`,
并标记 `miniapp = true`,将来由同步任务推到微信小程序。和行程截图机器人(run_ci.sh)分开,
不经 claude:说明文字按固定规则解析,几秒钟就好。

workflow telegram_photo.yml(repository_dispatch type telegram_photo)调用:
  python3 telegram-bot/photo.py

在 Telegram 里怎么用:
  · 发照片(可多张一组),说明里随便写,能认出这些:
      人物  老塔 / 阿塔尔 / GA / attal → Gabriel Attal;塞若内 / SS / séjourné → Stéphane Séjourné;
            两人 / 同框 / S&A(或两人都提到)→ S&A
      来源  @账号(如 @gabrielattal)、欧委会 / EC / EU → © European Union、欧洲议会 / EP → © European Union – EP、
            或「来源:xxx」(写在最后或单独一行)
      日期  2026-12-03 / 12.03 / 12月3日;不写就用转发原消息的日期,再不行用发送日
      合集  #标签(不带空格,如 #2026-11dump):同一个标签的照片归进同一个相册,dump 超过 10 张分几次发即可
      剩下的文字当图片说明
    一组图只有一张带说明时,整组都按这条说明存。
  · 认不出人物 → 先存为「待定」,机器人会提醒;**回复那张照片**补一句(如「老塔 ins」)就改好,整组一起改。
  · 每日简报审核:回复小程序机器人发来的草稿,「发布」/ 修改后的全文 / 「不发」(草稿由 digest.py 发出)。
  · 回复某张照片发「撤回」→ 删掉这张;「撤回 整组」→ 删掉整组;不回复直接发「撤回」→ 删最近一张。
  · 成功的照片会被点一个 👌;失败一定会回「⚠️」+ 日志链接。

需要 images 表新增的列见 scripts/sql/2026-12_images_miniapp.sql。
环境变量:TELEGRAM_BOT_TOKEN(照片机器人的 token)、SUPABASE_URL、SUPABASE_SERVICE_KEY
"""
import json
import os
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sb  # noqa: E402
import sensitive  # noqa: E402
import tg  # noqa: E402

PENDING = "待定"
UNDO_WORDS = {"撤回", "撤销", "删除", "/undo", "undo"}
WHO = "Telegram 照片机器人"
HELP = ("发照片给我就会存进图库并同步到小程序。\n"
        "说明里写人物(老塔 / 塞若内 / 两人)、来源(@账号、欧委会、欧洲议会)、日期(12.03)、合集(#2026-11dump),都可以省略。\n"
        "回复某张照片补一句说明可以修改;回复照片发「撤回」删掉,「撤回 整组」删整组。")

_PERSON = [
    ("Gabriel Attal", re.compile(r"老塔|阿塔尔|塔塔|attal|\bga\b|加布里埃尔", re.I)),
    ("Stéphane Séjourné", re.compile(r"塞若内|塞茹尔内|s[ée]journ[ée]|\bss\b|斯特凡", re.I)),
]
_BOTH = re.compile(r"两人|同框|s&a|\bsa\b", re.I)
_HANDLE = re.compile(r"@([A-Za-z0-9_.]{2,40})")
_ALBUM = re.compile(r"[#＃](\S{1,40})")
_SRC_EXPLICIT = re.compile(r"来源\s*[:：]\s*([^\n，,;；]+)")  # 到换行/逗号为止,所以「来源」写在最后
_SRC_EP = re.compile(r"欧洲议会|\bEP\b|european parliament", re.I)
_SRC_EU = re.compile(r"欧委会|欧盟委员会|欧盟|理事会|\bEC\b|\bEU\b|european (union|commission)|council", re.I)
_DATE_FULL = re.compile(r"(20\d\d)\s*[-./年]\s*(\d{1,2})\s*[-./月]\s*(\d{1,2})\s*日?")
_DATE_SHORT = re.compile(r"(?<![\d.])(\d{1,2})\s*[./月]\s*(\d{1,2})\s*日?(?![\d.])")


# ── 说明文字解析 ─────────────────────────────────────────────

def _safe_date(y, m, d):
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


def parse_caption(text, today=None):
    """说明文字 → {person, credit, date, title},认不出的字段不出现在结果里。"""
    today = today or date.today()
    text = (text or "").strip()
    meta, rest = {}, text

    a = _ALBUM.search(rest)
    if a:
        meta["album"] = a.group(1)
        rest = rest.replace(a.group(0), " ")

    found = [name for name, rx in _PERSON if rx.search(text)]
    if _BOTH.search(text) or len(found) == 2:
        meta["person"] = "S&A"
    elif found:
        meta["person"] = found[0]

    m = _SRC_EXPLICIT.search(rest)
    if m:
        meta["credit"] = m.group(1).strip()
        rest = rest.replace(m.group(0), " ")
    else:
        h = _HANDLE.search(rest)
        if h:
            meta["credit"] = "@" + h.group(1)
            rest = rest.replace(h.group(0), " ")
            handle = h.group(1).lower()
            if "person" not in meta:  # 官方账号能直接看出是谁
                if "attal" in handle:
                    meta["person"] = "Gabriel Attal"
                elif "sejourne" in handle or "séjourné" in handle:
                    meta["person"] = "Stéphane Séjourné"
        elif _SRC_EP.search(rest):
            meta["credit"] = "© European Union – EP"
        elif _SRC_EU.search(rest):
            meta["credit"] = "© European Union"

    m = _DATE_FULL.search(rest)
    d = _safe_date(*m.groups()) if m else None
    if not d:
        m = _DATE_SHORT.search(rest)
        if m:
            d = _safe_date(today.year, *m.groups())
            if d and d > today + timedelta(days=1):  # 1 月发「12.30」= 去年
                d = _safe_date(today.year - 1, *m.groups())
    if d:
        meta["date"] = d.isoformat()
        rest = rest.replace(m.group(0), " ")

    title = re.sub(r"\s+", " ", rest).strip(" ·,，;；")
    if title:
        meta["title"] = title[:200]
    return meta


def tag_for(credit):
    if not credit:
        return "其他"
    if credit.startswith("©"):
        return "官方活动"
    if credit.startswith("@"):
        return "社媒截图"
    return "其他"


# ── Telegram / Supabase 小工具 ───────────────────────────────

def _run_url():
    return (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
            f"{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")


def reply(msg, text):
    tg._api("sendMessage", {
        "chat_id": msg["chat"]["id"], "text": text[:4000],
        "reply_parameters": {"message_id": msg["message_id"], "allow_sending_without_reply": True},
    })


def react(msg, emoji="👌"):
    try:
        tg._api("setMessageReaction", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"],
                                       "reaction": [{"type": "emoji", "emoji": emoji}]})
    except Exception as e:  # 点不上表情不影响入库
        print(f"⚠️ reaction 失败: {e}", file=sys.stderr)


def _key(chat_id, message_id):
    return f"{chat_id}:{message_id}"


def _rows(params):
    return sb.get_all("images", {"select": "*", **params})


def _update(params, data):
    import requests
    r = requests.patch(f"{sb.URL}/rest/v1/images", params=params, json=data, timeout=30,
                       headers={**sb.HDR, "Content-Type": "application/json", "Prefer": "return=representation"})
    r.raise_for_status()
    return r.json()


def _storage_path(url):
    m = re.search(r"/storage/v1/object/public/gallery/(.+)$", url or "")
    return m.group(1) if m else ""


def _upload(data, obj, ctype):
    import requests
    r = requests.post(f"{sb.URL}/storage/v1/object/gallery/{obj}", data=data, timeout=60,
                      headers={**sb.HDR, "Content-Type": ctype, "x-upsert": "true"})
    r.raise_for_status()
    return f"{sb.URL}/storage/v1/object/public/gallery/{obj}"


def _download(msg):
    if msg.get("photo"):
        file_id = msg["photo"][-1]["file_id"]
    else:
        file_id = msg["document"]["file_id"]
    fpath = tg._api("getFile", {"file_id": file_id})["file_path"]
    ext = (pathlib.Path(fpath).suffix or ".jpg").lower()
    with urllib.request.urlopen(f"{tg.API}/file/bot{tg._token()}/{urllib.parse.quote(fpath)}", timeout=60) as r:
        data = r.read()
    ctype = {".png": "image/png", ".webp": "image/webp", ".heic": "image/heic"}.get(ext, "image/jpeg")
    return data, ext, ctype


def _describe(row):
    bits = [row.get("person") or PENDING, row.get("date") or ""]
    if row.get("credit"):
        bits.append(row["credit"])
    if row.get("title"):
        bits.append(row["title"][:40])
    return " · ".join(b for b in bits if b)


# ── 三种消息 ─────────────────────────────────────────────────

def handle_photo(msg):
    chat, mid = msg["chat"]["id"], msg["message_id"]
    key = _key(chat, mid)
    if _rows({"tg_msg": f"eq.{key}"}):  # GitHub 重复投递同一条
        print("已存过,跳过")
        return

    caption = (msg.get("caption") or "").strip()
    group = msg.get("media_group_id") or ""
    meta = parse_caption(caption) if caption else {}

    # 一组图只有一张带说明:没说明的那几张最多等 60 秒,借用同组带说明那张的说明
    if not caption and group:
        for _ in range(12):
            sib = [r for r in _rows({"tg_group": f"eq.{group}"}) if (r.get("note") or "").strip()]
            if sib:
                meta = parse_caption(sib[0]["note"])
                break
            time.sleep(5)

    origin = msg.get("forward_origin") or {}
    default_day = tg._paris(origin.get("date") or msg["date"])[:10]
    data, ext, ctype = _download(msg)
    url = _upload(data, f"miniapp/{default_day}_{chat}_{mid}{ext}", ctype)

    row = {
        "title": meta.get("title", ""),
        "person": meta.get("person", PENDING),
        "date": meta.get("date", default_day),
        "credit": meta.get("credit"),
        "tag": tag_for(meta.get("credit")),
        "drive_url": url,
        "note": caption,          # 原始说明;同组其它照片靠它认领说明
        "miniapp": True,
        "tg_msg": key,
        "tg_group": group or None,
        "album": meta.get("album"),
    }
    saved = sb.insert("images", row)[0]
    sb.audit("insert", "images", saved.get("id"), f"小程序图库 · {_describe(saved)}", who=WHO)

    # 带说明的那张存完后,把同组已经先存好(等超时、没借到说明)的照片补上
    if caption and group and meta:
        patch = {k: meta[k] for k in ("person", "date", "credit", "title", "album") if k in meta}
        if "credit" in patch:
            patch["tag"] = tag_for(patch["credit"])
        _update({"tg_group": f"eq.{group}", "note": "eq."}, patch)

    react(msg)
    if caption or not group:  # 一组图只在带说明那张下面回一次,不刷屏
        n = len(_rows({"tg_group": f"eq.{group}"})) if group else 1
        head = f"✅ 已存进小程序图库{'(这组按这条说明存)' if group else ''}:{_describe(saved)}"
        if saved["person"] == PENDING:
            head += "\n❓ 没认出是谁:回复这张照片说「老塔」「塞若内」或「两人」就能改。"
        print(head, f"(组内已存 {n} 张)" if group else "")
        reply(msg, head)


def _targets(msg, whole_group):
    chat = msg["chat"]["id"]
    to = msg.get("reply_to_message")
    if to:
        rows = _rows({"tg_msg": f"eq.{_key(chat, to['message_id'])}"})
    else:
        rows = sb.get_all("images", {"select": "*", "tg_msg": f"like.{chat}:*", "order": "id.desc", "limit": "1"})[:1]
    if rows and whole_group and rows[0].get("tg_group"):
        rows = _rows({"tg_group": f"eq.{rows[0]['tg_group']}"})
    return rows


def handle_undo(msg, whole_group):
    rows = _targets(msg, whole_group)
    if not rows:
        reply(msg, "没找到对应的照片。请回复(左滑)你发的那张照片再发「撤回」。")
        return
    for r in rows:
        sb.delete("images", {"id": f"eq.{r['id']}"})
        path = _storage_path(r.get("drive_url"))
        if path:
            sb.delete_storage("gallery", path)
        sb.audit("delete", "images", r["id"], f"照片机器人撤回 · {_describe(r)}", who=WHO)
    reply(msg, f"🗑️ 已从图库删除 {len(rows)} 张。")


def _digest_for(msg):
    """回复的是不是某天的简报草稿;是就返回那行 daily_digest。"""
    to = msg.get("reply_to_message")
    if not to:
        return None
    key = _key(msg["chat"]["id"], to["message_id"])
    rows = sb.get_all("daily_digest", {"select": "*", "tg_msg": f"like.*{key}*"})
    return next((r for r in rows if key in (r.get("tg_msg") or "").split(",")), None)


def handle_digest(msg, row, text):
    import requests
    word = text.strip().strip("。.!！ ")
    if word in ("发布", "可以", "ok", "OK", "好"):
        patch, done = {"status": "published", "final": row["draft"]}, "✅ 已发布(原文)"
    elif word in ("不发", "不发布", "撤回", "删除"):
        patch, done = {"status": "rejected", "final": None}, "🚫 这天的简报不进小程序"
    else:
        patch, done = {"status": "published", "final": sensitive.flagify(text.strip())}, "✅ 已按修改版发布"
    patch["published_at"] = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    requests.patch(f"{sb.URL}/rest/v1/daily_digest", params={"day": f"eq.{row['day']}"}, json=patch,
                   timeout=30, headers={**sb.HDR, "Content-Type": "application/json"}).raise_for_status()
    sb.audit("update", "daily_digest", row["day"], f"简报审核 · {done}", who=WHO)
    left = sensitive.hits(patch.get("final") or "")
    extra = f"\n⚠️ 发布版里还有敏感词:{'、'.join(left)}(要改的话再回复一次草稿)" if left else ""
    reply(msg, f"{done}:{row['day']}{extra}")


def handle_edit(msg, text):
    rows = _targets(msg, whole_group=True)
    if not rows:
        reply(msg, "没找到对应的照片。要改说明,请回复(左滑)那张照片本身。")
        return
    meta = parse_caption(text)
    patch = {k: meta[k] for k in ("person", "date", "credit", "title", "album") if k in meta}
    # 只回了人物词(「老塔」「两人」)是在补人物,别把原说明改成「老塔」
    leftover = patch.get("title", "")
    for _, rx in _PERSON:
        leftover = rx.sub("", leftover)
    if not _BOTH.sub("", leftover).strip():
        patch.pop("title", None)
    if "credit" in patch:
        patch["tag"] = tag_for(patch["credit"])
    if not patch:
        reply(msg, HELP)
        return
    for r in rows:
        _update({"id": f"eq.{r['id']}"}, patch)
        sb.audit("update", "images", r["id"], f"照片机器人修改 · {patch}", who=WHO)
    reply(msg, f"✏️ 已更新 {len(rows)} 张:{_describe({**rows[0], **patch})}")


def main():
    event = json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    msg = event["client_payload"]["message"]
    try:
        is_image = bool(msg.get("photo")) or (msg.get("document") or {}).get("mime_type", "").startswith("image/")
        text = (msg.get("text") or "").strip()
        words = text.split()
        if is_image:
            handle_photo(msg)
        elif words and words[0].split("@")[0].lower() in UNDO_WORDS:
            handle_undo(msg, whole_group=any(w in ("整组", "全部") for w in words[1:]))
        elif text and _digest_for(msg):
            handle_digest(msg, _digest_for(msg), text)
        elif text and msg.get("reply_to_message"):
            handle_edit(msg, text)
        else:
            reply(msg, HELP)
    except Exception as e:
        print(f"::error::{e}", file=sys.stderr)
        try:
            reply(msg, f"⚠️ 处理失败:{str(e)[:200]}\n日志:{_run_url()}\n可以稍后重发一次。")
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
