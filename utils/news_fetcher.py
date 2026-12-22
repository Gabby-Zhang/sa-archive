"""
新闻抓取共享模块 — 同时供两个入口使用：
  1. Streamlit 页面「抓取最新新闻」按钮 → fetch_all_news()
  2. GitHub Actions 定时任务 scripts/fetch_news.py → collect_news()

本模块不在顶层 import streamlit，保证 Actions 环境（无 streamlit）可直接使用。
"""
import os
import re
import json
import feedparser
import hashlib
import base64
import requests
from datetime import datetime
from urllib.parse import quote

_UA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0.0.0 Safari/537.36"
}


def _decode_gnews_url(gnews_url: str, timeout: int = 6, resolve_http: bool = True) -> str:
    """
    将 Google News RSS 文章链接解析为真实文章 URL。
    先尝试 Base64 解码（快，不需网络），失败则跟随 HTTP 跳转。
    两者均失败时原样返回。
    resolve_http=False 时只做 Base64（批量回填场景，避免逐条 HTTP 拖慢）。
    """
    # ── 1. Base64 尝试（新格式多为 protobuf，可能失败）──────
    try:
        for marker in ["/rss/articles/", "/articles/"]:
            if marker in gnews_url:
                article_id = gnews_url.split(marker)[1].split("?")[0].split("#")[0]
                padded = article_id + "=" * (-len(article_id) % 4)
                data = base64.urlsafe_b64decode(padded)
                for prefix in [b"https://", b"http://"]:
                    idx = data.find(prefix)
                    if idx != -1:
                        end = idx
                        while end < len(data) and 0x20 <= data[end] <= 0x7E:
                            end += 1
                        candidate = data[idx:end].decode("ascii", errors="ignore")
                        if "." in candidate and len(candidate) > 15 and "google.com" not in candidate:
                            return candidate
                break
    except Exception:
        pass

    if not resolve_http:
        return gnews_url

    # ── 2. HTTP 跳转（Streamlit Cloud 在美国可访问 Google）──
    try:
        resp = requests.get(
            gnews_url, allow_redirects=True, timeout=timeout, headers=_UA_HEADERS,
        )
        final = resp.url
        if "google.com" not in final and "." in final and len(final) > 15:
            return final
    except Exception:
        pass

    return gnews_url


# ── 直接媒体 RSS 源（真实文章 URL，无 Google 跳转）────────────────────────
# Google News 按相关度排序、只给前 ~100 条:搜人名时前排几乎全是几个月前的旧稿,新稿挤不进来
# (2026-10-29 每日汇总发现「SS 过去 24 小时 0 条」,而他正在加拿大出访)。`when:2d` 让 Google 只返回
# 近两天的稿件。搜索词照搬 ssga-news-monitor 的 SEJOURNE_*_QUERIES / ATTAL_EN_QUERIES,放在最前面。
_GN_EDITIONS = {
    "fr": "hl=fr&gl=FR&ceid=FR:fr", "en": "hl=en-GB&gl=GB&ceid=GB:en", "it": "hl=it&gl=IT&ceid=IT:it",
    "de": "hl=de&gl=DE&ceid=DE:de", "es": "hl=es&gl=ES&ceid=ES:es", "pl": "hl=pl&gl=PL&ceid=PL:pl",
}
_EU_PRESS_SITES = ("politico.eu", "euractiv.com", "reuters.com", "ft.com", "bloomberg.com",
                   "euronews.com", "euobserver.com")
_GN_RECENT_QUERIES = [
    ("fr", "Stéphane Séjourné when:2d"),
    ("fr", "Séjourné Commission when:2d"),
    ("en", '"Stéphane Séjourné" when:2d'),
    ("en", "Sejourne Commission when:2d"),
    ("en", "Sejourne (" + " OR ".join(f"site:{d}" for d in _EU_PRESS_SITES) + ") when:2d"),
    ("it", '"Stéphane Séjourné" when:2d'),
    ("it", "Séjourné Commissione when:2d"),
    ("de", '"Stéphane Séjourné" when:2d'),
    ("de", "Séjourné Kommission when:2d"),
    ("es", '"Stéphane Séjourné" when:2d'),
    ("es", "Séjourné Comisión when:2d"),
    ("es", "Sejourne (site:efe.com OR site:europapress.es) when:2d"),
    ("pl", '"Stéphane Séjourné" when:2d'),
    ("pl", "Séjourné Komisja Europejska when:2d"),
    ("pl", "Sejourne (site:gov.pl OR site:pap.pl) when:2d"),
    ("fr", "Attal Séjourné when:2d"),
    ("fr", '"Gabriel Attal" when:2d'),
    ("en", '"Gabriel Attal" when:2d'),
]
_GN_RECENT_FEEDS = [
    {"url": f"https://news.google.com/rss/search?q={quote(q)}&{_GN_EDITIONS[lang]}", "source": ""}
    for lang, q in _GN_RECENT_QUERIES
]

MEDIA_FEEDS = _GN_RECENT_FEEDS + [
    # 法国主流报纸
    {"url": "https://www.lemonde.fr/politique/rss_full.xml",                    "source": "lemonde.fr"},
    {"url": "https://www.lemonde.fr/international/rss_full.xml",                "source": "lemonde.fr"},
    {"url": "https://www.lefigaro.fr/rss/figaro_politique.xml",                 "source": "lefigaro.fr"},
    {"url": "https://www.lefigaro.fr/rss/figaro_international.xml",             "source": "lefigaro.fr"},
    {"url": "https://www.liberation.fr/arc/outboundfeeds/rss/?outputType=xml",  "source": "liberation.fr"},
    {"url": "https://www.lexpress.fr/rss/politique.xml",                        "source": "lexpress.fr"},
    {"url": "https://www.lepoint.fr/politique/rss.xml",                         "source": "lepoint.fr"},
    {"url": "https://www.lepoint.fr/monde/rss.xml",                             "source": "lepoint.fr"},
    {"url": "https://www.nouvelobs.com/politique/rss.xml",                      "source": "nouvelobs.com"},
    {"url": "https://www.mediapart.fr/articles/feed",                           "source": "mediapart.fr"},
    {"url": "https://feeds.leparisien.fr/leparisien/rss/politique",             "source": "leparisien.fr"},
    {"url": "https://www.la-croix.com/rss",                                     "source": "la-croix.com"},
    {"url": "https://www.humanite.fr/feed",                                     "source": "humanite.fr"},
    {"url": "https://www.latribune.fr/feed.xml",                               "source": "latribune.fr"},
    {"url": "https://www.challenges.fr/rss.xml",                               "source": "challenges.fr"},
    {"url": "http://www.slate.fr/rss.xml",                                      "source": "slate.fr"},
    {"url": "https://www.courrierinternational.com/feed/all/rss.xml",           "source": "courrierinternational.com"},
    {"url": "https://www.valeursactuelles.com/feed",                            "source": "valeursactuelles.com"},
    {"url": "https://www.ouest-france.fr/rss/une",                              "source": "ouest-france.fr"},
    {"url": "https://www.20minutes.fr/feeds/rss-politique.xml",                 "source": "20minutes.fr"},
    # TV & radio
    {"url": "https://www.francetvinfo.fr/politique.rss",                        "source": "francetvinfo.fr"},
    {"url": "https://www.europe1.fr/rss.xml",                                   "source": "europe1.fr"},
    {"url": "https://www.rfi.fr/fr/politiques/rss",                             "source": "rfi.fr"},
    {"url": "https://www.bfmtv.com/rss/politique/",                             "source": "bfmtv.com"},
    {"url": "https://www.radiofrance.fr/franceinter/rss",                       "source": "franceinter.fr"},
    {"url": "https://www.radiofrance.fr/franceculture/rss",                     "source": "franceculture.fr"},
    # 杂志 / people（人物专访、单人采访、关系类内容常出现在这里，按人名过滤后入库）
    {"url": "https://www.society-magazine.fr/feed/",                            "source": "society-magazine.fr"},
    {"url": "https://www.parismatch.com/rss/Actu.xml",                          "source": "parismatch.com"},
    {"url": "https://vsd.fr/feed/",                                             "source": "vsd.fr"},
    {"url": "https://www.public.fr/feed",                                       "source": "public.fr"},
    {"url": "https://www.closermag.fr/feed",                                    "source": "closermag.fr"},
    {"url": "https://www.nouvelobs.com/people/rss.xml",                         "source": "nouvelobs.com"},
    {"url": "https://www.telerama.fr/rss/une.xml",                              "source": "telerama.fr"},
    {"url": "https://www.lesinrocks.com/feed/",                                 "source": "lesinrocks.com"},
    {"url": "https://www.vanityfair.fr/feed/rss",                               "source": "vanityfair.fr"},
    {"url": "https://www.gqmagazine.fr/feed/rss",                               "source": "gqmagazine.fr"},
    # Médias européens / internationaux (pour Séjourné)
    {"url": "https://rss.politico.eu/politics",                                 "source": "politico.eu"},
    {"url": "https://www.france24.com/fr/europe/rss",                           "source": "france24.com"},
    {"url": "https://www.euractiv.com/feed/",                                   "source": "euractiv.com"},
    # Google News en secours (URLs nécessitent VPN/Google)
    {"url": "https://news.google.com/rss/search?q=Gabriel+Attal&hl=fr&gl=FR&ceid=FR:fr",                              "source": ""},
    {"url": "https://news.google.com/rss/search?q=Stéphane+Séjourné&hl=fr&gl=FR&ceid=FR:fr",                          "source": ""},
    {"url": "https://news.google.com/rss/search?q=Attal+Séjourné&hl=fr&gl=FR&ceid=FR:fr",                             "source": ""},
    # Séjourné 其它语种：每个 Google News 语言版只返回本语种稿件,他是欧盟委员,
    # 出访常只有外语媒体报(2026-10-22/23 澳大利亚之行只有意大利 ANSA 报了)
    {"url": "https://news.google.com/rss/search?q=%22Stéphane+Séjourné%22&hl=en-GB&gl=GB&ceid=GB:en",                 "source": ""},
    {"url": "https://news.google.com/rss/search?q=%22Stéphane+Séjourné%22&hl=it&gl=IT&ceid=IT:it",                    "source": ""},
    {"url": "https://news.google.com/rss/search?q=%22Stéphane+Séjourné%22&hl=de&gl=DE&ceid=DE:de",                    "source": ""},
    {"url": "https://news.google.com/rss/search?q=%22Stéphane+Séjourné%22&hl=es&gl=ES&ceid=ES:es",                    "source": ""},
    # 波兰语版(2026-10-23 加):10/26 华沙「产业之友」会议只有波兰媒体/gov.pl 预告
    {"url": "https://news.google.com/rss/search?q=%22Stéphane+Séjourné%22&hl=pl&gl=PL&ceid=PL:pl",                    "source": ""},
    # ANSA 布鲁塞尔栏目(ansa.it/europa)最稳定地报他的行程,单独定向一路
    {"url": "https://news.google.com/rss/search?q=Séjourné+site:ansa.it&hl=it&gl=IT&ceid=IT:it",                     "source": "ansa.it"},
    # Le Canard Enchaîné（无 RSS，通过 Google News 间接捕捉）
    {"url": "https://news.google.com/rss/search?q=Canard+Enchaîné+Attal&hl=fr&gl=FR&ceid=FR:fr",                      "source": "lecanardenchaine.fr"},
    {"url": "https://news.google.com/rss/search?q=Canard+Enchaîné+Séjourné&hl=fr&gl=FR&ceid=FR:fr",                   "source": "lecanardenchaine.fr"},
    # LCP – La Chaîne Parlementaire（议会电视台，直接 RSS，含 AN 直播报道与时政新闻）
    {"url": "https://lcp.fr/rss.xml",                                                                                  "source": "lcp.fr"},
]

# 关键词 → 人物映射
_KW_PERSON = [
    (["attal", "gabriel attal"],                          "Gabriel Attal"),
    (["séjourné", "sejourne", "stéphane séjourné"],       "Stéphane Séjourné"),
]


def _detect_person(text: str):
    t = text.lower()
    has_a = "attal" in t
    has_s = "séjourné" in t or "sejourne" in t
    if has_a and has_s:
        return "S&A"
    if has_a:
        return "Gabriel Attal"
    if has_s:
        return "Stéphane Séjourné"
    return None


def fetch_attal_officiel() -> list:
    """
    抓取 attalpresident.fr 官方竞选网站：
    通过 sitemap.xml 找出所有 /actualites/* 文章，
    解析 JSON-LD 提取标题、日期、描述。
    """
    BASE = "https://attalpresident.fr"
    items = []

    try:
        sitemap = requests.get(f"{BASE}/sitemap.xml", headers=_UA_HEADERS, timeout=15).text
        urls = re.findall(r"<loc>(https://attalpresident\.fr/actualites/[^<]+)</loc>", sitemap)
    except Exception as e:
        print(f"⚠️ attalpresident.fr sitemap 失败: {e}")
        return []

    for url in urls:
        try:
            r = requests.get(url, headers=_UA_HEADERS, timeout=15)
            json_lds = re.findall(
                r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', r.text, re.DOTALL
            )
            article = None
            for jld in json_lds:
                try:
                    data = json.loads(jld)
                    objs = data if isinstance(data, list) else [data]
                    for obj in objs:
                        if obj.get("@type") in ("NewsArticle", "Article", "BlogPosting"):
                            article = obj
                            break
                except Exception:
                    pass
                if article:
                    break

            if not article:
                continue

            date_raw = article.get("datePublished", "")
            try:
                pub_dt = datetime.fromisoformat(date_raw.replace("Z", "+00:00")).isoformat()
            except Exception:
                pub_dt = datetime.now().isoformat()

            items.append({
                "id":           hashlib.md5(url.encode()).hexdigest(),
                "title":        article.get("headline", "").strip(),
                "url":          url,
                "source":       "attalpresident.fr",
                "person":       "Gabriel Attal",
                "published_at": pub_dt,
                "summary":      article.get("description", "").strip()[:500],
            })
        except Exception as e:
            print(f"  ⚠️ 解析失败 {url}: {e}")

    print(f"  attalpresident.fr: {len(items)} 篇文章")
    return items


def ntfy_sa(fresh: list):
    """新入库的 S&A 同框报道 → ntfy,提醒人工鉴别是否收录大事记。谁先把它写进 news 表谁发(fetch_news / push.py)。"""
    lines = [f"· {i['title'][:60]}（{i['source']}）" for i in fresh[:3]]
    if len(fresh) > 3:
        lines.append(f"…等共 {len(fresh)} 篇")
    try:
        requests.post(
            f"https://ntfy.sh/{os.environ.get('NTFY_TOPIC', 'ss-calendar-update')}",
            data="\n".join(lines).encode("utf-8"),
            headers={"Title": "Found SA news - check & pin?", "Tags": "two_hearts"},
            timeout=10,
        )
        print(f"💗 已推送 {len(fresh)} 篇新同框报道提醒")
    except Exception as e:
        print(f"⚠️ ntfy 推送失败: {e}")


def collect_news(include_official: bool = True) -> list:
    """
    抓取全部新闻源（媒体 RSS + Google News + attalpresident.fr），
    返回去重后的条目列表，不写数据库 — 由调用方负责入库。
    include_official=False 跳过 attalpresident.fr（它要逐篇爬全站，Telegram 每 30 分钟的实时推送不跑）。
    """
    results = []
    seen_urls = set()

    for feed_info in MEDIA_FEEDS:
        is_google = "news.google.com" in feed_info["url"]
        try:
            feed = feedparser.parse(feed_info["url"])
        except Exception:
            continue

        for entry in feed.entries:
            raw_url = entry.get("link", "").strip()
            if not raw_url or raw_url in seen_urls:
                continue
            if "google.com" in raw_url and not is_google:
                continue

            title   = entry.get("title", "").strip()
            summary = entry.get("summary", "")
            person  = _detect_person(title + " " + summary)
            if not person:
                continue

            seen_urls.add(raw_url)

            # Google News 链接解码为真实文章 URL；解码失败则保留原链接
            url = _decode_gnews_url(raw_url) if is_google else raw_url

            url_hash = hashlib.md5(raw_url.encode()).hexdigest()  # ID 仍用原始 URL 去重
            try:
                pub_dt = datetime(*entry.published_parsed[:6]).isoformat()
            except Exception:
                pub_dt = datetime.now().isoformat()

            source = feed_info["source"]
            if not source:
                if " - " in title:
                    source = title.split(" - ")[-1].strip()
                elif hasattr(entry, "source"):
                    source = entry.source.get("title", "")

            results.append({
                "id":           url_hash,
                "title":        title.split(" - ")[0].strip() if is_google else title,
                "url":          url,
                "source":       source,
                "person":       person,
                "published_at": pub_dt,
                "summary":      summary[:500],
            })

    if include_official:
        results.extend(fetch_attal_officiel())
    return results


def collect_historical_google(person: str, after: str, before: str) -> list:
    """
    用 Google News 搜索的 after:/before: 日期算子回填某人某时间窗的历史新闻。
    带 hl=fr&gl=FR&ceid=FR:fr → 主要返回法语报道，限流远比 GDELT 宽松。
    供往期新闻页的「Google 导入」用，结果标 category='historical'。
    after / before 均为 'YYYY-MM-DD'，区间为 [after, before)。
    """
    QUERY = {
        "Gabriel Attal":     "Gabriel Attal",
        "Stéphane Séjourné": "Stéphane Séjourné",
        "S&A":               "Attal Séjourné",
    }
    q = QUERY.get(person, person)
    full = f"{q} after:{after} before:{before}"
    feed_url = (f"https://news.google.com/rss/search?q={requests.utils.quote(full)}"
                f"&hl=fr&gl=FR&ceid=FR:fr")
    try:
        feed = feedparser.parse(feed_url)
    except Exception:
        return []

    rows = []
    seen = set()
    for entry in feed.entries:
        raw_url = entry.get("link", "").strip()
        if not raw_url or raw_url in seen:
            continue
        title = entry.get("title", "").strip()
        detected = _detect_person(title)   # 标题含人名即可判定，未命中则跳过
        if not detected:
            continue
        seen.add(raw_url)

        # 来源：优先取 <source> 的发布商域名（lemonde.fr），回退显示名（Le Monde）
        source = ""
        src = entry.get("source")
        if src:
            m = re.search(r"https?://(?:www\.)?([^/]+)", src.get("href", "") or "")
            source = m.group(1) if m else (src.get("title", "") or "")
        if not source and " - " in title:
            source = title.split(" - ")[-1].strip()

        clean_title = title.rsplit(" - ", 1)[0].strip() if " - " in title else title
        try:
            pub = datetime(*entry.published_parsed[:6]).strftime("%Y-%m-%d")
        except Exception:
            pub = after

        # 批量回填只做快速 base64 解码；解不出就保留 google 跳转链接（点开仍可跳转）
        url = _decode_gnews_url(raw_url, resolve_http=False)
        rows.append({
            "id":           hashlib.md5(raw_url.encode()).hexdigest(),
            "title":        clean_title,
            "url":          url,
            "source":       source,
            "person":       detected,
            "published_at": pub,
            "summary":      (entry.get("summary", "") or "")[:500],
            "category":     "historical",
        })
    return rows


def fetch_all_news():
    """Streamlit 页面入口：抓取并写入数据库，返回条数。"""
    from utils.database import upsert_news  # 延迟 import，避免 Actions 环境引入 streamlit
    results = collect_news()
    if results:
        upsert_news(results)
    return len(results)
