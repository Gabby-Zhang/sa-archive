"""
管理员删掉的新闻(手机网页点 🗑️ / Streamlit 新闻页删除)。

为什么需要:只从 news 表删行,下次自动抓取(fetch_news / push.py / ssga-news-monitor)又会原样写回来。
所以删除时在 profile_items(person=S&A, section=news_deleted)记一行:key=新闻 id,value=JSON {"title"}。
同一篇从另一条路进来时链接不同、id 也不同,所以标题一样也算。

自动写入的地方都要过一遍 blocked();ssga-news-monitor 在别的仓库,它写回来的由 push.py 每 30 分钟清掉。
管理员自己重新添加同一篇时用 unblock_keys() 解除。本文件不依赖 streamlit / requests。
手机网页那边的写入在 pwa/functions/api/admin.js 的 newsDelete,格式要一致。
"""
import json
import re

PERSON, SECTION = "S&A", "news_deleted"
WHERE = {"select": "key,value", "person": f"eq.{PERSON}", "section": f"eq.{SECTION}"}   # 给 sb.get_all 用


def _norm(title):
    t = re.sub(r"[\W_]+", "", (title or "").lower())
    return t if len(t) >= 15 else ""      # 太短的标题容易撞上别的文章,只认 id


def row(news_id, title):
    return {"person": PERSON, "section": SECTION, "key": str(news_id),
            "value": json.dumps({"title": title or ""}, ensure_ascii=False)}


def parse(rows):
    """profile_items 的行 → {新闻 id: 归一化标题}。"""
    out = {}
    for r in rows or []:
        try:
            title = json.loads(r.get("value") or "{}").get("title")
        except (ValueError, AttributeError):
            title = ""
        out[str(r.get("key"))] = _norm(title)
    return out


def unblock_keys(item, deleted):
    """拦住这篇的那些记录的 key。"""
    t = _norm(item.get("title"))
    return [k for k, v in deleted.items() if k == str(item.get("id")) or (t and v == t)]


def blocked(item, deleted):
    return bool(unblock_keys(item, deleted))
