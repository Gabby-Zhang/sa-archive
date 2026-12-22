"""
把 Supabase + sejourn.ics 里「可以公开给手机网页(PWA)看」的数据导成 pwa/site/data.json。

由 .github/workflows/pwa_deploy.yml 定时跑,跑完连同静态页面一起部署到 Cloudflare Pages。
只导这些(和原小程序方案一致):
  - 行程:过去 30 天 ~ 未来 60 天的真实行程(跳过 [AN_AUTO]/[EU_AUTO]/[EP_MAYBE]/[COUNCIL_AUTO] 推测条目);
    标题机翻成中文、国名换国旗(网页不受小程序审核约束,涉华条目照常上)
  - 相册:images 表 miniapp=true、且不是「私下照片」的,按 album(#标签)分合集
  - 大事记:两人(person = S&A / 两人)的进 moments;塞若内 / 阿塔尔单人的进 solo(大事记页切换着看,首页、月历、访客提醒都不用),
    单人的不含自动同步的「日常行程」。都连同「相关内容」链接(event_links,不含上传的 PDF 附件)
  - 首页海报:管理员置顶的同框事件(profile_items featured_moment),没置顶取最新 S&A 事件
  - 每日简报:daily_digest 最近 14 天,有修改版用修改版;只上 status=published(默认自动发布,管理员撤下的不上)

  - 新闻:news 表,阿塔尔 7 天、两人 30 天、塞若内标题点名的 30 天(只在正文提到他的 7 天,各国报道太多太杂);标题机翻,只给标题和原文链接,不搬正文;
    同一件事多家报道合并成一条(others)

  - 塞若内行程汇总:data/sejourne_missions.json → 单独的 site/missions.json

环境变量:SUPABASE_URL、SUPABASE_SERVICE_KEY。
翻译缓存:pwa/.cache/translations.json(workflow 用 actions/cache 在 run 之间保留)。
"""
import hashlib
import json
import os
import pathlib
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone

import requests

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "telegram-bot"))
import sb          # noqa: E402
sys.path.insert(0, str(ROOT.parent))
import visitor_push  # noqa: E402
from utils import missions as mis, news_deleted, news_overrides, schedule_overrides  # noqa: E402

OUT = ROOT / "site" / "data.json"
CACHE = ROOT / ".cache" / "translations.json"
MANUAL = ROOT / "translations_manual.json"    # 人工译文(原文 → 中文,进 git),优先于机翻
ICS_URL = "https://raw.githubusercontent.com/Gabby-Zhang/sejourn-calendar/main/sejourn.ics"

SS, GA = "Stéphane Séjourné", "Gabriel Attal"
SA_NAMES = {"S&A", "两人"}
PREDICTED = ("[AN_AUTO]", "[EU_AUTO]", "[EP_MAYBE]", "[COUNCIL_AUTO]")
PAST_DAYS, FUTURE_DAYS = 60, 60
_CJK = re.compile(r"[\u4e00-\u9fff]")


def who(person):
    if person in SA_NAMES:
        return "sa"
    return {SS: "ss", GA: "ga"}.get(person, "")


def img_url(url):
    """和 utils/ui.gdrive_to_img_url 一样:Google Drive 分享链接 → 可直接显示的图片地址。"""
    url = (url or "").strip().split("\n")[0].split(",")[0].strip()
    if "/file/d/" in url:
        return f"https://lh3.googleusercontent.com/d/{url.split('/file/d/')[1].split('/')[0]}"
    if "drive.google.com" in url and "id=" in url:
        return f"https://lh3.googleusercontent.com/d/{url.split('id=')[1].split('&')[0]}"
    return url


# ── 翻译(Google 免费接口,同 telegram-bot/push.py)──────────────
_cache = {}
_tr_down = False     # 翻译接口连续失败就别再试,原文照样上


def zh(text):
    global _tr_down
    text = (text or "").strip()
    if not text or _CJK.search(text):
        return text
    if text in _cache:
        return _cache[text]
    if _tr_down:
        return text
    try:
        for wait in (10, 0):     # 被限流(429)就歇 10 秒再试一次
            r = requests.get("https://translate.googleapis.com/translate_a/single", timeout=10, params={
                "client": "gtx", "sl": "auto", "tl": "zh-CN", "dt": "t", "q": text[:500]})
            if r.status_code != 429 or not wait:
                break
            time.sleep(wait)
        time.sleep(0.2)
        r.raise_for_status()
        out = "".join(seg[0] for seg in r.json()[0] if seg and seg[0]).strip()
    except Exception as e:
        print(f"  翻译失败,本次其余标题保留原文({type(e).__name__}):{text[:60]}")
        _tr_down = True
        return text          # 不缓存,下次再试
    _cache[text] = out or text
    return _cache[text]


# ── 行程 ──────────────────────────────────────────────────
def parse_ics(text):
    """同行程日历页 _parse_ics。"""
    events, cur = [], {}
    for raw in text.splitlines():
        line = raw.strip()
        if line == "BEGIN:VEVENT":
            cur = {}
        elif line == "END:VEVENT":
            if cur.get("title") and cur.get("date"):
                events.append(cur)
            cur = {}
        elif line.startswith("SUMMARY:"):
            cur["title"] = line[8:].replace("\\,", ",").replace("\\n", " ").strip()
        elif line.startswith("DTSTART"):
            v = line.split(":")[-1][:8]
            try:
                cur["date"] = date(int(v[:4]), int(v[4:6]), int(v[6:8])).isoformat()
            except (ValueError, IndexError):
                pass
        elif line.startswith("LOCATION:"):
            cur["location"] = line[9:].replace("\\,", ",").strip()
        elif line.startswith("DESCRIPTION:") and "description" not in cur:
            cur["description"] = line[12:].replace("\\n", " ").replace("\\,", ",").strip()
        elif line.startswith("URL:"):
            cur["source_url"] = line[4:].strip()
    return events


_STOP = {"sejourne", "stephane", "gabriel", "attal", "executive", "president", "vice", "commission",
         "commissioner", "european", "europeenne", "meets", "meeting", "rencontre", "rencontrer", "with",
         "avec", "dans", "pour", "matinee", "apres", "midi", "soir", "bruxelles", "brussels", "paris",
         "about", "their", "sur", "les", "des", "une", "the", "and"}


def _tokens(title):
    """标题里有区分度的词(去重音、去常见词),用来判断同人同日两条是不是一件事。"""
    import unicodedata
    t = unicodedata.normalize("NFKD", title.lower()).encode("ascii", "ignore").decode()
    return {w for w in re.findall(r"[a-z]{4,}", t) if w not in _STOP}


def source_label(desc):
    d = desc or ""
    for tag, label in (("[EU_AV]", "有照片"), ("[NEWS_AUTO]", "新闻"), ("[PLAYBOOK]", "Playbook"),
                       ("[TELEGRAM]", "截图"), ("[MANUAL]", "手动"), ("[EP_AGENDA]", "议会议程")):
        if tag in d:
            return label
    return "官方日程"


def schedule():
    today = date.today()
    lo, hi = (today - timedelta(days=PAST_DAYS)).isoformat(), (today + timedelta(days=FUTURE_DAYS)).isoformat()
    raw = []
    try:
        r = requests.get(ICS_URL, timeout=20)
        r.raise_for_status()
        for e in parse_ics(r.text):
            raw.append({**e, "person": SS})
    except Exception as e:
        print(f"⚠️ ICS 读取失败:{e}")
    for row in sb.get_all("schedule", {"select": "id,person,event_date,title,location,description,source_url",
                                       "event_date": f"gte.{lo}"}):
        raw.append({"id": row.get("id"), "person": row.get("person"), "date": str(row.get("event_date") or "")[:10],
                    "title": row.get("title"), "location": row.get("location"),
                    "description": row.get("description"), "source_url": row.get("source_url")})

    # 管理员在行程日历页做的修正(改日期/标题、删除)
    try:
        raw = schedule_overrides.apply(raw, schedule_overrides.parse(sb.get_all("profile_items", {
            "select": "key,value", "person": f"eq.{schedule_overrides.PERSON}",
            "section": f"eq.{schedule_overrides.SECTION}"})))
    except Exception as e:
        print(f"⚠️ 行程修正读取失败,按原样导出:{e}")

    out, seen, kept = [], set(), {}
    for e in sorted(raw, key=lambda x: x.get("date") or ""):
        d, title, desc = e.get("date") or "", (e.get("title") or "").strip(), e.get("description") or ""
        p = who(e.get("person"))
        if not (lo <= d <= hi) or not title or not p or any(t in desc for t in PREDICTED):
            continue
        key = (p, d, re.sub(r"\W+", "", title.lower())[:40])
        if key in seen:
            continue
        seen.add(key)
        # 同人同日、有 ≥2 个有区分度的词重合 → 同一件事的另一种写法(Playbook/官网/ICS),留先到的(ICS 在前)
        toks = _tokens(title)
        if any(len(toks & t) >= 2 for t in kept.get((p, d), [])):
            continue
        kept.setdefault((p, d), []).append(toks)
        url = e.get("source_url") or ""
        out.append({"date": d, "p": p, "title": title, "orig": "",
                    "loc": (e.get("location") or "").strip(), "src": source_label(desc),
                    "url": url if url.startswith("http") else "",
                    # 网页管理员编辑时用来定位原条目:schedule 表的行给 id,官方日历的给 [原日期, 原标题]
                    **({"id": e["id"]} if e.get("id") else {"o": list(e.get("_orig") or (d, e["title"]))})})
    return out


def translate_schedule(items):
    """就地翻译标题和地点,从最新的翻起。"""
    for e in reversed(items):
        orig = e["title"]
        e["title"] = zh(orig)
        e["orig"] = orig if e["title"] != orig else ""
        e["loc"] = zh(e["loc"])


# ── 相册 ──────────────────────────────────────────────────
def albums():
    cols = "id,title,person,date,credit,album,tag,drive_url"
    q = {"miniapp": "is.true", "order": "date.desc,id.desc"}
    try:
        try:
            rows = sb.get_all("images", {"select": cols + ",video_url", **q})
        except Exception:   # 没跑 2026-12_images_video.sql:没有视频列,照片照常
            rows = sb.get_all("images", {"select": cols, **q})
    except Exception as e:   # 多半是 scripts/sql/2026-12_images_miniapp.sql 还没跑
        print(f"⚠️ 相册读取失败(images 表缺 miniapp/credit/album 列?):{e}")
        return []
    groups = {}
    for r in rows:
        if r.get("tag") == "私下照片" or not r.get("drive_url"):
            continue
        name = (r.get("album") or "").strip() or f"{str(r.get('date') or '')[:7]} 零散"
        groups.setdefault(name, []).append({
            "id": r["id"], "url": img_url(r["drive_url"]), "title": (r.get("title") or ""),
            "date": str(r.get("date") or "")[:10], "credit": r.get("credit") or "",
            "p": who(r.get("person")), **({"video": r["video_url"]} if r.get("video_url") else {})})
    out = []
    for name, photos in groups.items():
        ps = {ph["p"] for ph in photos if ph["p"]}
        credits = sorted({ph["credit"] for ph in photos if ph["credit"]})
        out.append({"name": name, "p": "sa" if len(ps) > 1 else (ps.pop() if ps else ""),
                    "credit": " / ".join(credits[:2]), "date": max(ph["date"] for ph in photos),
                    "photos": photos})
    out.sort(key=lambda a: a["date"], reverse=True)
    return out


# ── 大事记 / 首页海报 ───────────────────────────────────────
def event_links():
    """大事记的「📎 相关内容」:{event_id(字符串): [{t, src, url}]}。上传的 PDF 附件不公开,跳过。"""
    try:
        rows = sb.get_all("event_links", {"select": "id,event_id,title,url,type,source", "order": "created_at,id"})
    except Exception as e:   # 链接读不到不影响大事记本身
        print(f"⚠️ 相关内容读取失败:{e}")
        return {}
    out = {}
    for r in rows:
        url = (r.get("url") or "").strip()
        if not re.match(r"https?://", url, re.I) or "文件附件" in (r.get("type") or ""):
            continue
        out.setdefault(str(r.get("event_id")), []).append(
            {"t": (r.get("title") or "").strip(), "src": (r.get("source") or "").strip(), "url": url})
    return out


def moments():
    """返回 (两人的, 单人的)。"""
    links = event_links()
    rows = sb.get_all("events", {"select": "id,date,person,title,note,tag,image_url,source_url,source",
                                 "person": f'in.("S&A","两人","{SS}","{GA}")', "order": "date.desc,id.desc"})
    sa, solo = [], []
    for r in rows:
        if not r.get("date") or not r.get("title"):
            continue
        p, tag = who(r["person"]), (r.get("tag") or "").split(" · ")[0].strip()
        if p != "sa" and tag == "🗓️ 日常行程" and r.get("source") == "行程同步":
            continue   # 每天自动同步的单人行程,「行程」页已经有了;管理员改成别的类型就会显示
        (sa if p == "sa" else solo).append({
            "id": r["id"], "p": p, "date": str(r["date"])[:10], "title": r["title"],
            "note": (r.get("note") or ""), "tag": tag,
            "img": img_url(r.get("image_url")), "url": r.get("source_url") or "",
            **({"links": links[str(r["id"])]} if str(r["id"]) in links else {})})
    return sa, solo


def featured(ms):
    """返回 (首页海报那条, 是不是管理员置顶的)。"""
    fid = None
    try:
        rows = sb.get_all("profile_items", {"select": "value", "person": "eq.S&A",
                                            "section": "eq.featured_moment", "key": "eq.event_id"})
        if rows and str(rows[0].get("value") or "").strip():
            fid = int(rows[0]["value"])
    except Exception as e:
        print(f"⚠️ 置顶读取失败:{e}")
    pinned = next((m for m in ms if m["id"] == fid), None)
    return pinned or (ms[0] if ms else None), bool(pinned)


# ── 每日简报 ──────────────────────────────────────────────
def digests():
    lo = (date.today() - timedelta(days=14)).isoformat()
    try:
        rows = sb.get_all("daily_digest", {"select": "day,draft,final,status", "day": f"gte.{lo}",
                                           "status": "eq.published", "order": "day.desc"})
    except Exception as e:   # 多半是 daily_digest 表还没建(scripts/sql/2026-12_images_miniapp.sql)
        print(f"⚠️ 简报读取失败:{e}")
        return []
    return [{"day": str(r["day"])[:10], "text": r.get("final") or r.get("draft") or ""}
            for r in rows if (r.get("final") or r.get("draft"))]


# ── 新闻 ──────────────────────────────────────────────────
NEWS_DAYS = {"ga": 7, "ss": 30, "sa": 30}
NEWS_MAX = {"ga": 150, "ss": 200, "sa": 100}
SS_MENTION_DAYS = 7      # 标题里没有塞若内名字、只在正文提到的,只留这么多天
_SS_NAME = re.compile(r"s[ée]journ|сежурн|σεζουρν|塞若内|塞茹尔内", re.I)

# 同一家媒体去掉域名后缀还对不上的写法
_OUTLET_ALIAS = {"bfmtv": "bfm", "francetvinfo": "franceinfo", "lcpassembleenationale": "lcp", "tf1info": "tf1"}


def _outlet(src):
    """媒体名归一:「Le Parisien」=「leparisien.fr」,「BFM」=「bfmtv.com」。"""
    import unicodedata
    s = unicodedata.normalize("NFKD", (src or "").lower()).strip()
    s = "".join(c for c in s if not unicodedata.combining(c))
    if re.fullmatch(r"[\w-]+(\.[\w-]+)*\.[a-z]{2,}", s):
        s = re.sub(r"^(www|m|fr|en)\.(?=.+\.)", "", s)
        s = re.sub(r"(\.com?)?\.[a-z]+$", "", s)
    s = re.sub(r"[\W_]+", "", s)
    return _OUTLET_ALIAS.get(s, s)


def _news_time(raw):
    """→ (datetime UTC, 导出用字符串)。只有日期没有钟点的(手动补录)只导出日期;认不出返回 (None, "")。"""
    raw = str(raw or "").strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None, ""
    dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    if (dt.hour, dt.minute, dt.second) == (0, 0, 0):
        return dt, dt.date().isoformat()
    return dt, dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _same_story(a, b):
    """两组标题词是不是同一件事:至少 3 个有区分度的词重合,且占较短标题的六成。"""
    common = len(a & b)
    return common >= 3 and common / min(len(a), len(b)) >= 0.6


def news():
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=max(NEWS_DAYS.values()))).strftime("%Y-%m-%dT%H:%M:%S")
    try:
        rows = sb.get_all("news", {"select": "id,title,url,source,person,category,published_at",
                                   "published_at": f"gte.{since}", "order": "published_at.desc,id.desc"})
        deleted = news_deleted.parse(sb.get_all("profile_items", news_deleted.WHERE))   # 管理员删过的
        edited = news_overrides.parse(sb.get_all("profile_items", news_overrides.WHERE))    # 管理员改过标题 / 人物的
    except Exception as e:
        print(f"⚠️ 新闻读取失败:{e}")
        return []
    items = []
    for r in rows:
        p, title, url = who(edited.get(str(r["id"]), {}).get("person") or r.get("person")), (r.get("title") or "").strip(), r.get("url") or ""
        dt, at = _news_time(r.get("published_at"))
        if (r.get("category") == "historical" or news_deleted.blocked(r, deleted) or not p or not title or not url.startswith("http")
                or not dt or not now - timedelta(days=NEWS_DAYS[p]) <= dt <= now + timedelta(days=1)):
            continue
        if p == "ss" and not _SS_NAME.search(title) and dt < now - timedelta(days=SS_MENTION_DAYS):
            continue
        items.append((dt, p, title, url, (r.get("source") or "").strip(), at, str(r["id"])))
    items.sort(key=lambda x: x[0], reverse=True)

    out, stories, n = [], [], {}
    for dt, p, title, url, src, at, nid in items:
        toks, norm = _tokens(title), re.sub(r"\W+", "", title.lower())
        hit = next((s for s in stories if s["p"] == p and s["dt"] - dt <= timedelta(days=2)
                    and (s["norm"] == norm or _same_story(s["toks"], toks))), None)
        if hit:   # 同一家重复收录的不算「另有报道」
            it = hit["it"]
            it["ids"].append(nid)     # 管理员删除时整组一起删,不然下一家又冒出来
            if src and _outlet(src) not in {_outlet(x["src"]) for x in [it, *it.get("others", [])]}:
                it.setdefault("others", []).append({"src": src, "url": url})
            continue
        if n.get(p, 0) >= NEWS_MAX[p]:
            continue
        n[p] = n.get(p, 0) + 1
        it = {"at": at, "p": p, "orig": title, "src": src, "url": url, "ids": [nid]}
        stories.append({"p": p, "dt": dt, "norm": norm, "toks": toks, "it": it})
        out.append(it)
    for it in out:
        # 改标题时整组 id 都记了,换了一家排最前也还认得
        it["title"] = next((edited[i]["title"] for i in it["ids"] if edited.get(i, {}).get("title")), None) or zh(it["orig"])
        if it["title"] == it["orig"]:
            it["orig"] = ""
    return out


# ── 塞若内行程汇总(出差报销表)──────────────────────────────
def missions():
    """二级页 #missions 用,单独一个文件,点进去才加载。源数据进 git,更新流程见 skill sejourne-missions。"""
    source, trips = mis.load_missions()
    used = {mis.BASE} | {s for t in trips for s in t["stops"]}
    return {"source": source, "base": mis.BASE,
            "cities": {c: mis.CITIES[c] for c in sorted(used)},
            "country": {c: mis.CITY_COUNTRY[c] for c in sorted(used)},
            "labels": mis.COUNTRY_LABELS,
            "trips": [{"f": t["f"], "t": t["t"], "stops": t["stops"], "km": t["km"], "hotel": t["hotel"],
                       "taxi": t["taxi"], "role": mis.ROLE_LABEL.get(t["role"], ""), "only": t["role"] == "only",
                       "paris": t.get("paris") or "", "other": t.get("other") or "", "calp": t.get("calp") or [],
                       "note": t.get("note") or ""} for t in trips]}


def app_version():
    """页面代码的指纹:桌面上的 PWA 切回来时发现变了,就自己重新加载到新版(iPhone 桌面版没有刷新按钮)。"""
    h = hashlib.md5()
    for f in sorted(OUT.parent.glob("*")):
        if f.suffix in (".html", ".js", ".css"):
            h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:12]


def main():
    global _cache
    if CACHE.exists():
        _cache = json.loads(CACHE.read_text("utf-8"))
    _cache.update(json.loads(MANUAL.read_text("utf-8")))
    # 记开始读库的时间:手机网页靠它判断管理员刚改的内容有没有包含进来,生成途中改的不能算已包含
    started = datetime.now(timezone.utc).isoformat(timespec="minutes")
    ms, solo = moments()
    top, pinned = featured(ms)
    # 翻译接口会限流,一失败本次就不再翻:先翻近期行程和新闻,14 天前的旧行程最后慢慢补(翻过的有缓存)
    sched, recent = schedule(), (date.today() - timedelta(days=14)).isoformat()
    translate_schedule([e for e in sched if e["date"] >= recent])
    fresh_news = news()
    translate_schedule([e for e in sched if e["date"] < recent])
    data = {"generated_at": started, "featured": top, "pinned": pinned, "schedule": sched, "albums": albums(), "moments": ms, "solo": solo,
            "digests": digests(), "news": fresh_news, "push_key": visitor_push.public_key(),
            "app_ver": app_version()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    (OUT.parent / "missions.json").write_text(json.dumps(missions(), ensure_ascii=False, separators=(",", ":")), "utf-8")
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(_cache, ensure_ascii=False), "utf-8")
    print(f"✅ data.json:行程 {len(data['schedule'])}、合集 {len(data['albums'])}"
          f"(照片 {sum(len(a['photos']) for a in data['albums'])})、两人大事记 {len(ms)}、单人大事记 {len(solo)}、简报 {len(data['digests'])}、新闻 {len(data['news'])}")


if __name__ == "__main__":
    main()
