import streamlit as st
from supabase import create_client, Client
from utils import news_deleted, news_overrides, schedule_overrides

@st.cache_resource
def get_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

@st.cache_resource
def get_supabase_admin() -> Client:
    """使用 Service Role Key，绕过 RLS，用于管理员写操作"""
    url = st.secrets["SUPABASE_URL"]
    # 优先用 service role key；若未配置则回退到普通 key
    key = st.secrets.get("SUPABASE_SERVICE_KEY", st.secrets["SUPABASE_KEY"])
    return create_client(url, key)

# ── 操作审计日志 ─────────────────────────────────────────
def log_audit(action: str, table_name: str, record_id=None, detail: str = None):
    """记录一次管理员写操作。操作人从当前会话取（admin_sidebar 登录时写入）。

    永远不抛异常：日志写失败也绝不能拖垮正常的增删改操作。
    在每个写库点调用一次，action 用 insert/update/delete。
    """
    try:
        get_supabase_admin().table("audit_log").insert({
            "admin_name": st.session_state.get("admin_name") or "未知",
            "admin_role": st.session_state.get("admin_role") or "",
            "action": action,
            "table_name": table_name,
            "record_id": None if record_id is None else str(record_id),
            "detail": (detail or "")[:200],
        }).execute()
    except Exception:
        pass

def get_audit_log(limit=200):
    """读取最近的操作记录（供最终管理员的「操作记录」页用）。"""
    try:
        return (get_supabase_admin().table("audit_log").select("*")
                .order("created_at", desc=True).limit(limit).execute().data) or []
    except Exception:
        return []

# ── 行程人工修正(见 utils/schedule_overrides.py)────────────
def get_schedule_overrides() -> dict:
    """读取全部行程修正;失败返回空(照原样显示)。"""
    try:
        rows = (get_supabase_admin().table("profile_items").select("key,value")
                .eq("person", schedule_overrides.PERSON).eq("section", schedule_overrides.SECTION)
                .limit(1000).execute().data)
        return schedule_overrides.parse(rows)
    except Exception:
        return {}

def clear_schedule_override(key: str):
    (get_supabase_admin().table("profile_items").delete()
     .eq("person", schedule_overrides.PERSON).eq("section", schedule_overrides.SECTION)
     .eq("key", key).execute())

def save_schedule_override(person, day, title, hide, to=None):
    key, value = schedule_overrides.make(person, day, title, hide, to)
    clear_schedule_override(key)
    get_supabase_admin().table("profile_items").insert({
        "person": schedule_overrides.PERSON, "section": schedule_overrides.SECTION,
        "key": key, "value": value}).execute()

# ── 每日简报 ────────────────────────────────────────────
def get_digests(limit=30):
    """最近的每日简报(含草稿)。表不存在时抛异常,由页面提示。"""
    return (get_supabase_admin().table("daily_digest").select("*")
            .order("day", desc=True).limit(limit).execute().data) or []

def update_digest(day: str, data: dict, detail: str):
    get_supabase_admin().table("daily_digest").update(data).eq("day", day).execute()
    log_audit("update", "daily_digest", day, detail)

# ── 大事记 ──────────────────────────────────────────────
def get_events(person=None, keyword=None):
    db = get_supabase()
    query = db.table("events").select("*").order("date", desc=True)
    if person and person != "全部":
        query = query.eq("person", person)
    if keyword:
        query = query.ilike("title", f"%{keyword}%")
    return query.execute().data

def add_event(data: dict):
    db = get_supabase_admin()
    res = db.table("events").insert(data).execute()
    new_id = (res.data[0].get("id") if res.data else None)
    log_audit("insert", "events", new_id, data.get("title"))
    return res

def update_event(event_id: int, data: dict):
    db = get_supabase_admin()
    res = db.table("events").update(data).eq("id", event_id).execute()
    log_audit("update", "events", event_id, data.get("title"))
    return res

def delete_event(event_id: int):
    db = get_supabase_admin()
    res = db.table("events").delete().eq("id", event_id).execute()
    log_audit("delete", "events", event_id)
    return res

# ── 首页「上一次同框」置顶 ───────────────────────────────
# 复用 profile_items 作为站点级键值存储：person="S&A" / section="featured_moment" / key="event_id"。
# 人物档案页只查两位真人 + 四个已知 section，这条记录不会泄漏到其它页面，也无需改库结构。
_FEAT_FILTER = dict(person="S&A", section="featured_moment", key="event_id")

def get_featured_sa_event_id():
    """管理员置顶的「上一次同框」事件 id；未设置返回 None（首页回退到取最新 S&A 事件）。"""
    try:
        rows = (get_supabase().table("profile_items").select("value")
                .eq("person", "S&A").eq("section", "featured_moment")
                .eq("key", "event_id").limit(1).execute().data) or []
        if rows and str(rows[0].get("value") or "").strip():
            return int(rows[0]["value"])
    except Exception:
        pass
    return None

def set_featured_sa_event_id(event_id):
    """置顶某条 S&A 事件作为「上一次同框」；传 None 清除置顶（恢复自动取最新）。"""
    db = get_supabase_admin()
    existing = (db.table("profile_items").select("id")
                .eq("person", "S&A").eq("section", "featured_moment")
                .eq("key", "event_id").limit(1).execute().data) or []
    if event_id is None:
        if existing:
            db.table("profile_items").delete().eq("id", existing[0]["id"]).execute()
        log_audit("update", "profile_items", "featured_moment", "清除「上一次同框」置顶")
        return
    if existing:
        db.table("profile_items").update({"value": str(event_id)}) \
            .eq("id", existing[0]["id"]).execute()
    else:
        db.table("profile_items").insert({**_FEAT_FILTER, "value": str(event_id)}).execute()
    log_audit("update", "profile_items", "featured_moment", f"置顶「上一次同框」为事件 {event_id}")

# ── 新闻 ────────────────────────────────────────────────
def get_news(person=None, keyword=None, limit=50, offset=0, day=None):
    db = get_supabase()
    # range(start, end) 两端均包含，end = offset + limit（多取1条用于判断是否有下一页）
    query = db.table("news").select("*").order("published_at", desc=True).range(offset, offset + limit)
    if person and person not in ("全部", "All"):
        query = query.eq("person", person)
    if keyword:
        # 标题或来源任一命中（专访常用引言当标题、不含媒体/人名，搜来源才找得到）
        query = query.or_(f"title.ilike.%{keyword}%,source.ilike.%{keyword}%")
    if day:
        # published_at 是带时间的时间戳，按当天 [day 00:00, 次日 00:00) 过滤
        from datetime import date as _date, timedelta as _td
        d = day if isinstance(day, _date) else _date.fromisoformat(str(day))
        query = query.gte("published_at", d.isoformat()).lt("published_at", (d + _td(days=1)).isoformat())
    return query.execute().data

def upsert_news(items: list):
    db = get_supabase_admin()
    # 去重：同一批次内按 id 去重
    seen = {}
    for item in items:
        seen[item["id"]] = item
    deleted = _news_deleted()     # 管理员删过的不再写回来
    unique_items = [i for i in seen.values() if not news_deleted.blocked(i, deleted)]
    if not unique_items:
        return None
    try:      # 手机网页上改过人物的,别覆盖回去
        rows = (db.table("profile_items").select("key,value").eq("person", news_overrides.PERSON)
                .eq("section", news_overrides.SECTION).limit(5000).execute().data)
        unique_items = news_overrides.keep_person(unique_items, news_overrides.parse(rows))
    except Exception:
        pass
    return db.table("news").upsert(unique_items, on_conflict="id").execute()

def _news_deleted():
    try:
        rows = (get_supabase_admin().table("profile_items").select("key,value")
                .eq("person", news_deleted.PERSON).eq("section", news_deleted.SECTION).limit(5000).execute().data)
        return news_deleted.parse(rows)
    except Exception:
        return {}

def add_news_manual(data: dict):
    db = get_supabase_admin()
    res = db.table("news").insert(data).execute()
    new_id = (res.data[0].get("id") if res.data else None)
    keys = news_deleted.unblock_keys({**data, "id": new_id}, _news_deleted())
    if keys:   # 以前删过、现在自己加回来:解除拦截
        (db.table("profile_items").delete().eq("person", news_deleted.PERSON)
         .eq("section", news_deleted.SECTION).in_("key", keys).execute())
    log_audit("insert", "news", new_id, data.get("title"))
    return res

def delete_news(news_id: str):
    """删除并记住,自动抓取不会再写回来(见 utils/news_deleted.py)。"""
    db = get_supabase_admin()
    old = db.table("news").select("title").eq("id", news_id).execute().data
    title = old[0].get("title") if old else ""
    row = news_deleted.row(news_id, title)
    (db.table("profile_items").delete().eq("person", row["person"]).eq("section", row["section"])
     .eq("key", row["key"]).execute())
    db.table("profile_items").insert(row).execute()
    res = db.table("news").delete().eq("id", news_id).execute()
    log_audit("delete", "news", news_id, title)
    return res

# ── 文件上传记录 ─────────────────────────────────────────
def get_files(person=None):
    db = get_supabase()
    query = db.table("files").select("*").order("created_at", desc=True)
    if person and person != "全部":
        query = query.eq("person", person)
    return query.execute().data

def add_file(data: dict):
    db = get_supabase_admin()
    res = db.table("files").insert(data).execute()
    new_id = (res.data[0].get("id") if res.data else None)
    log_audit("insert", "files", new_id, data.get("title") or data.get("filename"))
    return res

# ── Supabase Storage 上传 ────────────────────────────────
def upload_to_storage(bucket: str, filename: str, data: bytes, content_type: str) -> str:
    """上传文件到 Supabase Storage，返回公开 URL。
    使用前请在 Supabase 控制台创建对应 bucket（设为 public）。
    """
    import uuid as _uuid
    sb = get_supabase_admin()
    path = f"{_uuid.uuid4().hex[:8]}_{filename}"
    sb.storage.from_(bucket).upload(
        path=path,
        file=data,
        file_options={"content-type": content_type, "upsert": "true"},
    )
    return sb.storage.from_(bucket).get_public_url(path)

# ── Cloudinary 图片上传 ──────────────────────────────────
def upload_to_cloudinary(filename: str, data: bytes, folder: str = "events") -> str:
    """上传图片到 Cloudinary，返回公开 URL。
    凭据存 secrets.toml 的 [cloudinary]（cloud_name/api_key/api_secret），所有管理员共用，
    不依赖任何人的私人网盘 —— 谁登录都能传。免费额度约 25GB，远大于 Supabase Storage。
    """
    import cloudinary
    import cloudinary.uploader
    cfg = st.secrets["cloudinary"]
    cloudinary.config(
        cloud_name=cfg["cloud_name"],
        api_key=cfg["api_key"],
        api_secret=cfg["api_secret"],
        secure=True,
    )
    res = cloudinary.uploader.upload(data, folder=folder, resource_type="image")
    return res["secure_url"]
