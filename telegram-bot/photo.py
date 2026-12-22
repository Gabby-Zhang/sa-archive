#!/usr/bin/env python3
"""
照片机器人(第二个 Telegram 机器人,只收照片):把扒到的照片发过去 → 存进图库 `images`,
并标记 `miniapp = true`,存完自动触发 pwa_deploy.yml,手机网页(PWA)相册几分钟内更新。和行程截图机器人(run_ci.sh)分开,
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
      标签  #dump #volta(可以写几个,标签里不带空格):网页相册按标签筛选;#SS #GA 归到人物。回复照片重写标签 = 整个换掉
      剩下的文字当图片说明
    一组图只有一张带说明时,整组都按这条说明存。
  · 认不出人物 → 先存为「待定」,机器人会提醒;**回复那张照片**补一句(如「老塔 ins」)就改好,整组一起改。
  · 每日简报修改:回复照片机器人发来的简报,修改后的全文 / 「不发」撤下 / 「发布」重新上(由 digest.py 自动发布)。
  · 回复某张照片发「撤回」→ 删掉这张;「撤回 整组」→ 删掉整组;不回复直接发「撤回」→ 删最近一张。
  · 视频也收(≤20MB,Telegram 机器人的下载上限):压成 720p 再存,封面图进 drive_url、视频进 video_url;
    回复里报 Storage 已用容量,超过上限(GALLERY_LIMIT_MB,默认 1000)的 90% 就拒收视频,给照片留空间。
  · 成功的照片会被点一个 👌;失败一定会回「⚠️」+ 日志链接。

需要 images 表新增的列见 scripts/sql/2026-12_images_miniapp.sql。
环境变量:TELEGRAM_BOT_TOKEN(照片机器人的 token)、SUPABASE_URL、SUPABASE_SERVICE_KEY
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sb  # noqa: E402
import tg  # noqa: E402
from photo_tags import split_tags  # noqa: E402

PENDING = "待定"
UNDO_WORDS = {"撤回", "撤销", "删除", "/undo", "undo"}
TG_MAX = 20 * 1024 * 1024          # Telegram Bot API getFile 的上限
LIMIT_MB = int(os.environ.get("GALLERY_LIMIT_MB") or 1000)  # Supabase 免费版 Storage 约 1GB
WHO = "Telegram 照片机器人"
HELP = ("发照片或视频(20MB 以内)给我就会存进图库并放进网页相册。\n"
        "说明里写人物(老塔 / 塞若内 / 两人)、来源(@账号、欧委会、欧洲议会)、日期(12.03)、标签(#dump #volta,可以几个),都可以省略。\n"
        "回复某张照片补一句说明可以修改;回复照片发「撤回」删掉,「撤回 整组」删整组。")

# SS / GA / SA 前后只要不是字母就算,#SS_June_Dump、#GA2026 也能认出(\b 把下划线、数字、汉字当成同一个词)
_PERSON = [
    ("Gabriel Attal", re.compile(r"老塔|阿塔尔|塔塔|attal|(?<![a-z])ga(?![a-z])|加布里埃尔", re.I)),
    ("Stéphane Séjourné", re.compile(r"塞若内|塞茹尔内|s[ée]journ[ée]|(?<![a-z])ss(?![a-z])|斯特凡", re.I)),
]
_BOTH = re.compile(r"两人|同框|s&a|(?<![a-z])sa(?![a-z])", re.I)
_HANDLE = re.compile(r"@([A-Za-z0-9_.]{2,40})")
_TAG = re.compile(r"[#＃]([^\s#＃,，、;；]{1,40})")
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

    _, tags = split_tags(" ".join(_TAG.findall(rest)))   # 人物由下面的 _PERSON 从全文认
    if tags:
        meta["album"] = " ".join(tags)
    rest = _TAG.sub(" ", rest)

    # @账号 里碰巧有 ss / ga 不算(@ss_fan);带姓的账号(@gabrielattal)照样算
    names = _HANDLE.sub(lambda m: m.group(0) if re.search(r"attal|s[ée]journ", m.group(0), re.I) else " ", text)
    found = [name for name, rx in _PERSON if rx.search(names)]
    if _BOTH.search(names) or len(found) == 2:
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


def _video(msg):
    """消息里的视频对象(直接发的,或作为文件发的 / GIF);不是视频返回 None。"""
    doc = msg.get("document") or {}
    return msg.get("video") or (doc if doc.get("mime_type", "").startswith("video/") else None)


def _storage_mb(prefix=""):
    """gallery bucket 已用多少 MB(递归子目录)。"""
    import requests
    total, offset = 0, 0
    while True:
        r = requests.post(f"{sb.URL}/storage/v1/object/list/gallery", headers=sb.HDR, timeout=30,
                          json={"prefix": prefix, "limit": 1000, "offset": offset})
        r.raise_for_status()
        items = r.json()
        for it in items:
            if it.get("id"):
                total += (it.get("metadata") or {}).get("size", 0) / 1048576
            else:  # 没有 id 的是子目录
                total += _storage_mb(f"{prefix}/{it['name']}".strip("/"))
        if len(items) < 1000:
            return total
        offset += 1000


def compress(data, ext):
    """视频 → (720p H.264 mp4, 封面 jpg)。码率不超过原片,也不超过 1.5Mbps(一分钟约 12MB 封顶)。"""
    with tempfile.TemporaryDirectory() as td:
        src, out, jpg = (pathlib.Path(td) / n for n in (f"src{ext}", "out.mp4", "poster.jpg"))
        src.write_bytes(data)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(src)], capture_output=True, text=True, check=True).stdout.strip() or 0)
        rate = min(1500, max(150, int(len(data) * 8 / 1000 / dur))) if dur else 1500
        scale = "scale='if(gt(iw,ih),-2,min(720,iw))':'if(gt(iw,ih),min(720,ih),-2)',scale=trunc(iw/2)*2:trunc(ih/2)*2"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?",
                        "-vf", scale, "-c:v", "libx264", "-preset", "veryfast", "-crf", "27",
                        "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out)], check=True, timeout=420)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(min(1, dur / 2)), "-i", str(out),
                        "-frames:v", "1", "-q:v", "4", str(jpg)], check=True, timeout=60)
        return out.read_bytes(), jpg.read_bytes()


def _download(msg):
    if msg.get("photo"):
        file_id = msg["photo"][-1]["file_id"]
    else:
        file_id = (_video(msg) or msg["document"])["file_id"]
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
    bits += ["#" + t for t in split_tags(row.get("album"))[1]]
    return " · ".join(b for b in bits if b)


# ── 三种消息 ─────────────────────────────────────────────────

def handle_photo(msg):
    chat, mid = msg["chat"]["id"], msg["message_id"]
    key = _key(chat, mid)
    if _rows({"tg_msg": f"eq.{key}"}):  # GitHub 重复投递同一条
        print("已存过,跳过")
        return

    video, used = _video(msg), None
    if video:
        if (video.get("file_size") or 0) > TG_MAX:
            reply(msg, "⚠️ 没存:视频超过 20MB,Telegram 不让机器人下载。压缩或剪短一点再发。")
            return
        try:
            _rows({"select": "video_url", "limit": "1", "id": "eq.0"})
        except Exception:
            reply(msg, "⚠️ 没存:数据库还没有视频字段。先在 Supabase 运行 scripts/sql/2026-12_images_video.sql。")
            return
        used = _storage_mb()
        if used > LIMIT_MB * 0.9:
            reply(msg, f"⚠️ 没存:图库空间快满了({used:.0f} / {LIMIT_MB} MB),先不收视频,照片还能发。")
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
    base, video_url = f"miniapp/{default_day}_{chat}_{mid}", None
    if video:
        data, poster = compress(data, ext)
        video_url = _upload(data, f"{base}.mp4", "video/mp4")
        url = _upload(poster, f"{base}.jpg", "image/jpeg")
        used += (len(data) + len(poster)) / 1048576
    else:
        url = _upload(data, f"{base}{ext}", ctype)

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
    if video_url:  # 只有视频才带这一列,没跑视频 SQL 时照片照常能存
        row["video_url"] = video_url
    saved = sb.insert("images", row)[0]
    sb.audit("insert", "images", saved.get("id"), f"网页相册 · {_describe(saved)}", who=WHO)

    # 带说明的那张存完后,把同组已经先存好(等超时、没借到说明)的照片补上
    if caption and group and meta:
        patch = {k: meta[k] for k in ("person", "date", "credit", "title", "album") if k in meta}
        if "credit" in patch:
            patch["tag"] = tag_for(patch["credit"])
        _update({"tg_group": f"eq.{group}", "note": "eq."}, patch)

    react(msg)
    if caption or not group:  # 一组图只在带说明那张下面回一次,不刷屏
        n = len(_rows({"tg_group": f"eq.{group}"})) if group else 1
        head = f"✅ 已存进图库(网页相册){'(这组按这条说明存)' if group else ''}:{_describe(saved)}"
        if saved["person"] == PENDING:
            head += "\n❓ 没认出是谁:回复这张照片说「老塔」「塞若内」或「两人」就能改。"
        if video:
            head += f"\n🎬 视频压缩后 {len(data) / 1048576:.1f} MB,图库共用 {used:.0f} / {LIMIT_MB} MB"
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
        for path in filter(None, (_storage_path(r.get("drive_url")), _storage_path(r.get("video_url")))):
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
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    if word in ("发布", "可以", "ok", "OK", "好"):
        patch, done = {"status": "published", "final": row.get("final") or row["draft"], "published_at": now}, "✅ 已发布"
    elif word in ("不发", "不发布", "撤回", "删除"):
        patch, done = {"status": "rejected"}, "🚫 不发(已发布的会从网页撤下)"
    elif row.get("status") == "published":
        patch, done = {"final": text.strip(), "published_at": now}, "✅ 网页已换成修改版"
    else:   # 改稿只存草稿,发不发由管理员再说一句
        patch, done = {"status": "pending", "final": text.strip()}, "💾 修改版已存、还没发布,回复「发布」就上网页"
    requests.patch(f"{sb.URL}/rest/v1/daily_digest", params={"day": f"eq.{row['day']}"}, json=patch,
                   timeout=30, headers={**sb.HDR, "Content-Type": "application/json"}).raise_for_status()
    sb.audit("update", "daily_digest", row["day"], f"简报修改 · {done}", who=WHO)
    reply(msg, f"{done}:{row['day']}")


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
        is_image = bool(msg.get("photo") or _video(msg)) or (msg.get("document") or {}).get("mime_type", "").startswith("image/")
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
