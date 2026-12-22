"""
独立新闻抓取脚本 — 供 GitHub Actions 定时调用。
抓取逻辑全部在 utils/news_fetcher.py（与页面按钮共用同一份源列表），
本脚本只负责连接 Supabase 入库，并对新发现的 S&A 同框报道推送 ntfy 提醒。
"""
import os
import sys
from pathlib import Path

# 让 utils 包可被 import（脚本位于 scripts/ 子目录）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from supabase import create_client
from utils.news_fetcher import collect_news, ntfy_sa
from utils import news_deleted, news_overrides

SUPABASE_URL = os.environ["SUPABASE_URL"]
# 优先 service key（RLS 收紧后 anon 不可写）；缺失时回退 anon key
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ["SUPABASE_KEY"]
db = create_client(SUPABASE_URL, SUPABASE_KEY)


def notify_new_sa(items: list):
    """新的 S&A 同框报道 → ntfy 推送，提醒人工鉴别是否收录大事记。"""
    sa_items = [i for i in items if i.get("person") == "S&A"]
    if not sa_items:
        return
    # 只对数据库里不存在的（真正新发现的）推送
    ids = [i["id"] for i in sa_items]
    try:
        existing = db.table("news").select("id").in_("id", ids).execute().data or []
        existing_ids = {r["id"] for r in existing}
    except Exception:
        return
    fresh = [i for i in sa_items if i["id"] not in existing_ids]
    if not fresh:
        return

    ntfy_sa(fresh)


results = collect_news()

if results:
    seen = {}
    for item in results:
        seen[item["id"]] = item
    # 管理员删过的不再写回来
    deleted = news_deleted.parse(db.table("profile_items").select("key,value").eq("person", news_deleted.PERSON)
                                 .eq("section", news_deleted.SECTION).limit(5000).execute().data)
    unique = [i for i in seen.values() if not news_deleted.blocked(i, deleted)]
    unique = news_overrides.keep_person(unique, news_overrides.parse(   # 手机网页上改过人物的,别覆盖回去
        db.table("profile_items").select("key,value").eq("person", news_overrides.PERSON)
        .eq("section", news_overrides.SECTION).limit(5000).execute().data))
    notify_new_sa(unique)   # 必须在 upsert 之前比对，否则全都"已存在"
    if unique:
        db.table("news").upsert(unique, on_conflict="id").execute()
    print(f"✅ 抓取完成，共处理 {len(unique)} 条新闻")
else:
    print("⚠️ 未获取到任何新闻")
