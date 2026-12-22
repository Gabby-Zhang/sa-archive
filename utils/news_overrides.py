"""
管理员在手机网页上改过的新闻(中文标题 / 人物)。

为什么不直接改 news 表:fetch_news 每天三次按 id 覆盖写入,改了又会变回去;而且标题原文还要用来去重、
判断是不是点名塞若内。所以修正单独记在 profile_items(person=S&A, section=news_override):
key=新闻 id,value=JSON {"title": 网页显示的中文标题, "person": 人物},两项都可缺。

pwa/build_data.py 导出时套用;人物另外在 news 表里直接改一份,自动抓取写库前过一遍 keep_person() 免得改回去。
写入在 pwa/functions/api/admin.js 的 newsSave / newsAdd,格式要一致。本文件不依赖 streamlit / requests。
"""
import json

PERSON, SECTION = "S&A", "news_override"
WHERE = {"select": "key,value", "person": f"eq.{PERSON}", "section": f"eq.{SECTION}"}   # 给 sb.get_all 用


def parse(rows):
    """profile_items 的行 → {新闻 id: {"title", "person"}};坏掉的行跳过。"""
    out = {}
    for r in rows or []:
        try:
            v = json.loads(r.get("value") or "")
        except ValueError:
            continue
        if isinstance(v, dict):
            out[str(r.get("key"))] = v
    return out


def keep_person(items, overrides):
    """自动抓取写库前调用:人物以管理员改过的为准。"""
    return [{**i, "person": overrides[str(i["id"])]["person"]}
            if overrides.get(str(i.get("id")), {}).get("person") else i for i in items]
