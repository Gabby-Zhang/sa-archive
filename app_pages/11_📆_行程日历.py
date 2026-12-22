import streamlit as st
import re
import requests
from datetime import date, timedelta
from utils.auth import admin_sidebar, is_super_admin
from utils.i18n import t
from utils.database import (get_supabase_admin, add_event, log_audit, get_schedule_overrides,
                            save_schedule_override, clear_schedule_override)
from utils.schedule_overrides import apply as apply_overrides, fingerprint
from utils.eu_av import fetch_sejourne_av

admin_sidebar()

st.title(t("schedule_title"))
st.caption(t("schedule_caption"))

SEJOURNE_COLOR = "#4A90D9"
ATTAL_COLOR    = "#C9A84C"

# Séjourné ICS 文件托管在 GitHub 公开仓库
_ICS_URL = "https://raw.githubusercontent.com/Gabby-Zhang/sejourn-calendar/main/sejourn.ics"


def _parse_ics(text: str) -> list:
    """解析 ICS 文本，返回事件列表。"""
    events, current = [], {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT":
            if current.get("title") and current.get("date"):
                events.append(current)
            current = {}
        elif line.startswith("SUMMARY:"):
            current["title"] = line[8:].replace("\\,", ",").replace("\\n", " ").strip()
        elif line.startswith("DTSTART"):
            # DTSTART;VALUE=DATE:YYYYMMDD  或  DTSTART:YYYYMMDDTHHMMSSZ
            val = line.split(":")[-1][:8]
            try:
                y, m, d_ = int(val[:4]), int(val[4:6]), int(val[6:8])
                current["date"] = date(y, m, d_).isoformat()
            except (ValueError, IndexError):
                pass
        elif line.startswith("LOCATION:"):
            current["location"] = line[9:].replace("\\,", ",").strip()
        elif line.startswith("DESCRIPTION:") and "description" not in current:
            # 只取事件本身的第一条（后面 VALARM 里也有 DESCRIPTION）；含 [EU_AV] 即影像库来源
            current["description"] = line[12:].replace("\\n", " ").replace("\\,", ",").strip()
        elif line.startswith("URL:"):
            current["source_url"] = line[4:].strip()
    return events


@st.cache_data(ttl=300, show_spinner=False)
def get_sejourne_schedule() -> list:
    """从 GitHub ICS 文件读取 Séjourné 日程，缓存 5 分钟。"""
    import time as _time
    # 加时间戳（5 分钟精度）绕过 GitHub CDN 缓存
    bust = int(_time.time() // 300)
    r = requests.get(f"{_ICS_URL}?_={bust}", timeout=15)
    r.raise_for_status()
    # 只返回原始事件列表，状态在展示时实时计算（避免缓存过期导致 past/upcoming 错误）
    return _parse_ics(r.text)


@st.cache_data(ttl=300, show_spinner=False)
def get_attal_schedule() -> list:
    """从 Supabase schedule 表读取 Attal 行程。失败时抛出异常，由调用方提示。"""
    rows = (get_supabase_admin()
            .table("schedule")
            .select("*")
            .eq("person", "Gabriel Attal")
            .order("event_date", desc=False)
            .execute().data)
    return rows or []


@st.cache_data(ttl=300, show_spinner=False)
def get_sejourne_db_schedule() -> list:
    """Supabase schedule 表里的 Séjourné 行程（Playbook 入库 + 新闻监控抽取的 [NEWS_AUTO]）。
    失败返回空列表（左栏主数据仍是 ICS，不让这里拖垮整栏）。"""
    try:
        rows = (get_supabase_admin()
                .table("schedule")
                .select("*")
                .eq("person", "Stéphane Séjourné")
                .order("event_date", desc=False)
                .execute().data) or []
    except Exception:
        return []
    return [{
        "id":          r.get("id"),
        "title":       r.get("title", ""),
        "date":        str(r.get("event_date", ""))[:10],
        "location":    r.get("location", "") or "",
        "source_url":  r.get("source_url", "") or "",
        "description": r.get("description", "") or "",
    } for r in rows if r.get("title") and r.get("event_date")]


@st.cache_data(ttl=300, show_spinner=False)
def _overrides() -> dict:
    """管理员对行程的人工修正（改日期/标题、隐藏）。"""
    return get_schedule_overrides()


@st.cache_data(ttl=1800, show_spinner=False)
def get_sejourne_av() -> list:
    """欧盟影像库里提到 Séjourné 的影像条目，缓存 30 分钟。失败返回空列表。"""
    try:
        return fetch_sejourne_av(limit=30)
    except Exception:
        return []


# ── 卡片渲染 ─────────────────────────────────────────────────────────────────
_DESC_IMG_RE = re.compile(r"图: (https?://\S+)")


def _desc_image(description: str) -> str:
    """Telegram 截图入库时把图床链接写在 description 的「| 图: <url>」里，取出来显示缩略图。"""
    m = _DESC_IMG_RE.search(description or "")
    return m.group(1) if m else ""


def _event_card(title: str, ev_date: str, location: str,
                status: str, color: str, source_url: str = "",
                description: str = ""):
    if status in ("upcoming", "ongoing"):
        bg           = f"background:var(--cb);border-left:4px solid {color}"
        date_color   = color
        opacity      = "1"
    else:
        bg           = f"background:var(--cb2);border-left:3px solid var(--bd)"
        date_color   = "var(--t3)"
        opacity      = "0.7"

    # 徽章
    badge = ""
    if status == "ongoing":
        badge = (f'<span style="background:{color};color:white;font-size:0.62rem;'
                 f'padding:0.03rem 0.35rem;border-radius:3px;margin-left:0.4rem">进行中</span>')
    elif status == "upcoming":
        try:
            delta = (date.fromisoformat(ev_date) - date.today()).days
            if delta == 0:
                lbl = "今天"
            elif delta == 1:
                lbl = "明天"
            elif 2 <= delta <= 7:
                lbl = f"{delta} 天后"
            else:
                lbl = ""
            if lbl:
                badge = (f'<span style="background:{color};color:white;font-size:0.62rem;'
                         f'padding:0.03rem 0.35rem;border-radius:3px;margin-left:0.4rem">'
                         f'{lbl}</span>')
        except ValueError:
            pass

    # 自动同步/来源标签（按 description 里的标记渲染）
    an_badge = ""
    if description and "[AN_AUTO]" in description:
        an_badge = (f'<span style="color:#888;font-size:0.62rem;'
                    f'border:1px solid #888;border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">🏛️ AN</span>')
    elif description and "[EU_AUTO]" in description:
        # 欧盟委员会例会（按惯例推测，非官方确认）
        an_badge = (f'<span style="color:{SEJOURNE_COLOR};font-size:0.62rem;'
                    f'border:1px solid {SEJOURNE_COLOR};border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">🇪🇺 例会·推测</span>')
    elif description and "[COUNCIL_AUTO]" in description:
        # 竞争力理事会（他的理事会配置，默认出席）
        an_badge = (f'<span style="color:{SEJOURNE_COLOR};font-size:0.62rem;'
                    f'border:1px solid {SEJOURNE_COLOR};border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">🇪🇺 理事会·推测</span>')
    elif description and "[EP_MAYBE]" in description:
        # 他分管领域的议会委员会（ITRE/IMCO）开会，可能出席
        an_badge = (f'<span style="color:#888;font-size:0.62rem;'
                    f'border:1px solid #888;border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">🏛️ 议会·可能</span>')
    elif description and "[EP_AGENDA]" in description:
        # 议会委员会议程里点名了他
        an_badge = (f'<span style="color:{SEJOURNE_COLOR};font-size:0.62rem;'
                    f'border:1px solid {SEJOURNE_COLOR};border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">🏛️ 议会议程</span>')
    elif description and "[NEWS_AUTO]" in description:
        # 新闻监控从当天 SS/GA 报道里抽出的活动（Sonnet 抽取，可能有误）
        an_badge = (f'<span style="color:#888;font-size:0.62rem;'
                    f'border:1px solid #888;border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">📰 新闻</span>')
    elif description and "[EU_AV]" in description:
        # 来自欧盟影像库的会议线索
        an_badge = (f'<span style="color:#888;font-size:0.62rem;'
                    f'border:1px solid #888;border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">📷 影像库</span>')
    elif description and "[TELEGRAM]" in description:
        # 管理员经 Telegram 机器人发来的截图/文字，Claude 解析入库
        an_badge = (f'<span style="color:#888;font-size:0.62rem;'
                    f'border:1px solid #888;border-radius:3px;padding:0.02rem 0.3rem;'
                    f'margin-left:0.4rem">📱 截图</span>')

    loc_html  = (f'<div style="color:var(--t3);font-size:0.73rem;margin-top:0.15rem">'
                 f'📍 {location}</div>') if location else ""
    link_html = (f' <a href="{source_url}" target="_blank" '
                 f'style="color:#4A90D9;font-size:0.75rem">🔗</a>') if source_url else ""
    img_url  = _desc_image(description)
    img_html = (f'<a href="{img_url}" target="_blank"><img src="{img_url}" '
                f'style="max-width:160px;max-height:120px;border-radius:6px;'
                f'margin-top:0.35rem;display:block"></a>') if img_url else ""

    st.markdown(
        f'<div style="{bg};border-radius:0 8px 8px 0;padding:0.55rem 0.85rem;margin:0.3rem 0;opacity:{opacity}">'
        f'<div style="color:{date_color};font-size:0.73rem;font-weight:600">{ev_date}{badge}{an_badge}</div>'
        f'<div style="color:var(--t1);font-size:0.88rem;margin-top:0.1rem;line-height:1.35">{title}{link_html}</div>'
        f'{loc_html}{img_html}'
        f'</div>',
        unsafe_allow_html=True)


def _section_header(label: str):
    st.markdown(
        f'<div style="color:var(--t3);font-size:0.72rem;font-weight:600;'
        f'letter-spacing:0.04em;margin:0.6rem 0 0.2rem">{label}</div>',
        unsafe_allow_html=True
    )


# ── 收入大事记：把一条行程存进 events 表 ──────────────────────────────────────
# 大事记是中文档案，行程原文多为法/英；表单预填原文，管理员手动译成中文再保存。
# 只在「已发生」的行程上出现按钮，并跳过 AN 议会预测条目（[AN_AUTO]）。
# 行程同步默认「日常行程」（列首即默认选中）；重大宣布/重要事件供手动改选
_IMPORT_TAG_OPTIONS = ["🗓️ 日常行程", "⭐ 重要行程/事件", "📣 重大宣布",
                       "📅 大事记", "🎙️ 采访", "📋 官方声明", "📰 新闻报道", "⚪ 其他"]
_PERSON_OPTIONS     = ["Gabriel Attal", "Stéphane Séjourné", "S&A"]


def _event_dup_count(source_url: str) -> int:
    """events 表里同来源链接的条目数，用于重复提示（无链接时返回 0）。"""
    if not source_url:
        return 0
    try:
        rows = (get_supabase_admin().table("events").select("id")
                .eq("source_url", source_url).execute().data) or []
        return len(rows)
    except Exception:
        return 0


@st.dialog("⬆️ 收入大事记")
def _import_to_timeline(entry: dict):
    """弹窗：把行程条目预填进表单，管理员译成中文后存入大事记。"""
    st.caption("行程原文多为法语/英语，请把标题译成中文后再保存。")
    dup = _event_dup_count(entry.get("source_url", ""))
    if dup:
        st.warning(f"大事记里已有 {dup} 条相同来源链接的记录，重复保存会产生多条。")

    try:
        _default_date = date.fromisoformat(str(entry.get("date", ""))[:10])
    except ValueError:
        _default_date = date.today()
    _p    = entry.get("person", "")
    _pidx = _PERSON_OPTIONS.index(_p) if _p in _PERSON_OPTIONS else 0

    with st.form("import_to_timeline_form"):
        i_title = st.text_input("标题（译成中文）*", value=entry.get("title", ""))
        ic1, ic2 = st.columns(2)
        with ic1:
            i_date   = st.date_input("日期", value=_default_date)
            i_person = st.selectbox("人物", _PERSON_OPTIONS, index=_pidx,
                                    help="两人同框选 S&A")
        with ic2:
            i_tag = st.selectbox("类型标签", _IMPORT_TAG_OPTIONS)
            i_src = st.text_input("来源链接（可选）", value=entry.get("source_url", "") or "")
        i_loc  = st.text_input("地点（可选）", value=entry.get("location", "") or "")
        i_note = st.text_area("内容摘要（可选）", height=68)
        if st.form_submit_button("✅ 保存到大事记", use_container_width=True):
            if not i_title.strip():
                st.warning("请先填写中文标题")
            else:
                try:
                    note = i_note.strip()
                    if i_loc.strip():
                        note = f"📍 {i_loc.strip()}" + (f"\n{note}" if note else "")
                    # add_event 内部已写审计日志，这里不再重复记录
                    add_event({
                        "date":       str(i_date),
                        "person":     i_person,
                        "title":      i_title.strip(),
                        "source":     "行程同步",
                        "source_url": i_src or "",
                        "note":       note,
                        "tag":        i_tag,
                        # Telegram 截图行程：截图一并带进大事记
                        "image_url":  entry.get("image_url", "") or "",
                    })
                    st.success("✅ 已收入大事记")
                    st.rerun()
                except Exception as _e:
                    st.error(f"保存失败：{_e}")


# ── 编辑 / 删除行程（仅最终管理员）────────────────────────────────────────────
def _delete_schedule(person: str, ev: dict):
    """删除一条行程：schedule 表的删行；ICS/影像库的只能隐藏。两者都记修正，免得自动抽取又写回来。"""
    if ev.get("id"):
        get_supabase_admin().table("schedule").delete().eq("id", ev["id"]).execute()
    day, title = ev.get("_orig") or (ev["date"], ev["title"])
    save_schedule_override(person, day, title, hide=True)
    log_audit("delete", "schedule", ev.get("id"), f"{person} {ev['date']} {ev['title']}")


def _update_schedule(person: str, ev: dict, new: dict):
    """修改一条行程。new = {date, title, location, source_url}。"""
    day, title = ev.get("_orig") or (ev["date"], ev["title"])
    to = {k: new[k] for k in ("date", "title", "location")}
    old_key, new_key = fingerprint(person, day, title), fingerprint(person, new["date"], new["title"])
    if ev.get("id"):
        get_supabase_admin().table("schedule").update({
            "event_date": new["date"], "title": new["title"], "location": new["location"],
            "source_url": new["source_url"]}).eq("id", ev["id"]).execute()
        clear_schedule_override(new_key)          # 改回曾经隐藏过的写法时，别把自己藏掉
        if new_key != old_key:
            save_schedule_override(person, day, title, hide=True, to=to)
    else:
        save_schedule_override(person, day, title, hide=False, to=to)
    log_audit("update", "schedule", ev.get("id"),
              f"{person} {ev['date']} {ev['title'][:60]} → {new['date']} {new['title']}")


@st.dialog("✏️ 编辑行程")
def _edit_schedule(person: str, ev: dict):
    """弹窗：改日期/标题/地点，或删除。ev 用 date 字段；没有 id 的是 ICS/影像库条目。"""
    if not is_super_admin():
        st.error("仅最终管理员可用")
        return
    if not ev.get("id"):
        st.caption("这条来自官方日历/影像库：修改只作用于档案馆和手机网页，不会动原日历。")
    with st.form("edit_schedule_form"):
        e_date  = st.date_input("日期", value=date.fromisoformat(ev["date"]))
        e_title = st.text_area("标题", value=ev["title"], height=100)
        e_loc   = st.text_input("地点", value=ev.get("location") or "")
        e_url   = st.text_input("来源链接", value=ev.get("source_url") or "", disabled=not ev.get("id"))
        save    = st.form_submit_button("💾 保存", use_container_width=True, type="primary")
        sure    = st.checkbox("确认删除这条行程")
        remove  = st.form_submit_button("🗑️ 删除", use_container_width=True)
    if not (save or remove):
        return
    new_title = " ".join(e_title.split())
    if save and not new_title:
        st.warning("标题不能为空")
        return
    if remove and not sure:
        st.warning("要删除，请先勾选「确认删除」")
        return
    try:
        if save:
            _update_schedule(person, ev, {"date": str(e_date), "title": new_title,
                                          "location": e_loc.strip(), "source_url": e_url.strip()})
        else:
            _delete_schedule(person, ev)
    except Exception as _e:
        st.error(f"操作失败：{_e}")
        return
    get_attal_schedule.clear()
    get_sejourne_db_schedule.clear()
    _overrides.clear()
    st.rerun()


def _sejourne_row(ev: dict, status: str, key: str):
    """渲染一条 Séjourné 行程；管理员模式下，真实的已发生条目附「收入大事记」按钮。

    ev 可携带 description（用于 [EU_AUTO]/[EU_AV] 徽章）、source_url（🔗 链接）。
    [EU_AUTO] 是按惯例推测的例会，非确定行程，不出收录按钮。
    """
    desc = ev.get("description", "")
    src  = ev.get("source_url", "")

    def _card():
        _event_card(ev.get("title", ""), ev.get("date", ""),
                    ev.get("location", ""), status, SEJOURNE_COLOR,
                    source_url=src, description=desc)

    is_predicted = any(t in desc for t in ("[EU_AUTO]", "[EP_MAYBE]", "[COUNCIL_AUTO]"))
    importable = (st.session_state.get("is_admin")
                  and status in ("past", "ongoing") and not is_predicted)

    editable = is_super_admin() and not ev.get("_guess")   # 本页现算的例会推测没有可改的源
    if importable or editable:
        _cols = st.columns([11 - editable - importable] + [1] * (editable + importable),
                           vertical_alignment="center")
        with _cols[0]:
            _card()
        if editable:
            with _cols[-1]:
                if st.button("✏️", key=f"edit_ss_{key}", help="编辑 / 删除",
                             use_container_width=True):
                    _edit_schedule("Stéphane Séjourné", ev)
    else:
        _card()

    if importable:
        with _cols[1]:
            if st.button("⬆️", key=f"imp_ss_{key}", help="收入大事记",
                         use_container_width=True):
                _import_to_timeline({
                    "title":      ev.get("title", ""),
                    "date":       ev.get("date", ""),
                    "location":   ev.get("location", "") or "",
                    "source_url": src,
                    "person":     "Stéphane Séjourné",
                    "image_url":  _desc_image(desc),
                })


# ── 欧盟委员会例会推测（类比 GA 的 [AN_AUTO]）─────────────────────────────────
# 委员会例会惯例：平时周三在布鲁塞尔；遇欧洲议会斯特拉斯堡全会周则改周二在斯堡。
# 据此为未来若干周推测一条例会，标 [EU_AUTO] 徽章「🇪🇺 例会·推测」，不入库、不出收录按钮。
# 斯特拉斯堡全会周（取周一）来自 EP 2026 官方会期表；逢 8 月夏休不开会。
# 惯例有例外（如 2026-10-27 在布鲁塞尔改周二开），所以按周去重：某周行程里已有例会
# （ICS 的 [EU_AUTO]——sejourn-calendar 已按冯德莱恩日程/例会照片定好日期——或标题是例会的影像库条目），
# 这一周就不再自己推测。
_STRASBOURG_WEEK_MONDAYS_2026 = {
    date(2026, 1, 19), date(2026, 2, 9),  date(2026, 3, 9),  date(2026, 4, 27),
    date(2026, 5, 18), date(2026, 6, 15), date(2026, 7, 6),  date(2026, 9, 14),
    date(2026, 10, 5), date(2026, 10, 19), date(2026, 11, 23), date(2026, 12, 14),
}


_COLLEGE_RE = re.compile(   # 例会标题（排除 College of Europe 之类）
    r"\b(weekly|hebdomadaire)\b.{0,30}\b(college|collège|von der leyen commission)\b"
    r"|\bcollege (of commissioners )?meeting"
    r"|\b(meeting|réunion) (of|du) (the )?(college|collège)\b(?! (of|d.)europe)",
    re.I,
)


def predict_college_meetings(busy_dates: set, college_dates: set = frozenset(),
                             weeks_ahead: int = 6) -> list:
    """推测未来 weeks_ahead 周的委员会例会日期。

    busy_dates：已有真实行程的日期 ISO 集合——命中则跳过（避免与确定行程重复）。
    college_dates：行程里已有例会的日期 ISO 集合——所在那一周整周不再推测。
    返回 ev 字典列表（带 [EU_AUTO] 标记）。
    """
    today = date.today()
    out = []
    monday = today - timedelta(days=today.weekday())   # 本周一
    college_weeks = {d - timedelta(days=d.weekday())
                     for d in (date.fromisoformat(x) for x in college_dates)}
    for w in range(weeks_ahead + 1):
        wk_mon = monday + timedelta(weeks=w)
        if wk_mon in college_weeks:                     # 这周的例会已有（ICS 或影像库）
            continue
        if wk_mon in _STRASBOURG_WEEK_MONDAYS_2026:
            meet, loc = wk_mon + timedelta(days=1), "Strasbourg（斯特拉斯堡）"   # 周二
        else:
            meet, loc = wk_mon + timedelta(days=2), "Bruxelles（布鲁塞尔）"      # 周三
        if meet < today or meet.month == 8:            # 过去的、或 8 月夏休跳过
            continue
        if meet.isoformat() in busy_dates:             # 当天已有真实行程，不重复
            continue
        out.append({
            "title":       "🔵 欧盟委员会每周例会（按惯例推测）",
            "date":        meet.isoformat(),
            "location":    loc,
            "description": "[EU_AUTO]",
            "_guess":      True,
            "source_url":  "https://commission.europa.eu/about/organisation/college-commissioners_en",
        })
    return out


# ── 欧盟影像库缩略图框（行程列表之外的浏览视图，带略缩图）──────────────────────
_AV_TYPE_EMOJI = {"VIDEO": "🎥", "PHOTO": "📷", "REPORTAGE": "📷"}


def _av_card(item: dict):
    """渲染一条欧盟影像库条目（带略缩图、链接）。"""
    emoji = _AV_TYPE_EMOJI.get(item.get("type", ""), "📷")
    thumb = item.get("thumbnail", "")
    url   = item.get("url", "")
    thumb_html = (
        f'<a href="{url}" target="_blank">'
        f'<img src="{thumb}" style="width:64px;height:48px;object-fit:cover;'
        f'border-radius:5px;flex-shrink:0" loading="lazy"></a>'
    ) if thumb else ""
    link_html = (f' <a href="{url}" target="_blank" '
                 f'style="color:#4A90D9;font-size:0.75rem">🔗</a>') if url else ""
    st.markdown(
        f'<div style="background:var(--cb2);border-left:3px solid {SEJOURNE_COLOR};'
        f'border-radius:0 8px 8px 0;padding:0.5rem 0.7rem;margin:0.3rem 0;'
        f'display:flex;gap:0.6rem;align-items:center">'
        f'{thumb_html}'
        f'<div style="min-width:0">'
        f'<div style="color:var(--t3);font-size:0.72rem;font-weight:600">'
        f'{emoji} {item.get("date", "")}</div>'
        f'<div style="color:var(--t1);font-size:0.85rem;margin-top:0.1rem;'
        f'line-height:1.3">{item.get("title", "")}{link_html}</div>'
        f'</div></div>',
        unsafe_allow_html=True)


def _av_row(item: dict, key: str):
    """缩略图框里的一条；管理员附「收入大事记」按钮（预填来源链接）。"""
    if st.session_state.get("is_admin"):
        _c1, _c2 = st.columns([11, 1], vertical_alignment="center")
        with _c1:
            _av_card(item)
        with _c2:
            if st.button("⬆️", key=f"imp_av_{key}", help="收入大事记",
                         use_container_width=True):
                _import_to_timeline({
                    "title":      item.get("title", ""),
                    "date":       item.get("date", ""),
                    "location":   "",
                    "source_url": item.get("url", ""),
                    "person":     "Stéphane Séjourné",
                })
    else:
        _av_card(item)


# ── 页面主体：并排两栏 ───────────────────────────────────────────────────────
col_s, col_a = st.columns(2)

# ════════════════════════════════════════════════════════════════════════════
# 左栏：Stéphane Séjourné（自动抓取）
# ════════════════════════════════════════════════════════════════════════════
with col_s:
    st.markdown(
        f'<div style="color:{SEJOURNE_COLOR};font-size:1.05rem;font-weight:700;'
        f'margin-bottom:0.2rem">🔵 Stéphane Séjourné</div>',
        unsafe_allow_html=True
    )
    st.caption("📡 " + t("sched_ss_src"))
    st.caption(t("sched_ss_legend"))

    if st.button("🔄", key="refresh_s", help=t("sched_refresh")):
        st.cache_data.clear()
        st.rerun()

    with st.spinner(t("sched_loading")):
        try:
            s_events = get_sejourne_schedule()
        except Exception as _e:
            st.error(f"读取失败：{_e}")
            s_events = []

    # 补充源 ⓪：Supabase schedule 表里的 SS 行程（Playbook + 新闻监控 [NEWS_AUTO]），
    # 同日同标题的跳过
    _known = {(str(e.get("date", ""))[:10], e.get("title", "").strip().lower()) for e in s_events}
    for _r in get_sejourne_db_schedule():
        if (_r["date"], _r["title"].strip().lower()) in _known:
            continue
        _known.add((_r["date"], _r["title"].strip().lower()))
        s_events.append(_r)

    # 官方日历已有的日期，作为后续两个补充源的去重基准
    _ics_dates = {str(e.get("date", ""))[:10] for e in s_events}
    # 影像库条目已由 sejourn-calendar 写进 ICS（[EU_AV]）的，按链接去重
    _known_urls = {e.get("source_url") for e in s_events if e.get("source_url")}

    # 补充源 ①：欧盟影像库——日历未列出当天行程时，把影像条目当作会议线索加进来
    # （已加入日历的同一天就跳过，避免重复——“看一下是否已有重复，没有才加”）
    _av_all = get_sejourne_av()       # 完整列表留给底部缩略图框；这里按日期去重后并进行程
    for _it in _av_all:
        if _it["date"] in _ics_dates or _it["url"] in _known_urls:
            continue
        _ics_dates.add(_it["date"])
        s_events.append({
            "title":       _it["title"],
            "date":        _it["date"],
            "location":    "",
            "source_url":  _it["url"],
            "description": "[EU_AV]",
        })

    # 补充源 ②：按惯例推测的委员会每周例会（[EU_AUTO]），同样避开已有真实行程的日期
    _college_dates = {
        str(e.get("date", ""))[:10] for e in s_events
        if "[EU_AUTO]" in (e.get("description") or "")
        or _COLLEGE_RE.search(e.get("title") or "")
    }
    _guesses = predict_college_meetings(_ics_dates, _college_dates)

    # 人工修正放在所有去重之后套用：去重要按原条目比，否则删掉的会从另一个源冒回来
    s_events = apply_overrides(s_events, _overrides(), person="Stéphane Séjourné") + _guesses

    # 实时计算 status（不依赖缓存时的日期判断）
    _today = date.today()
    for ev in s_events:
        try:
            ev_date = date.fromisoformat(ev["date"])
            if ev_date < _today:
                ev["status"] = "past"
            elif ev_date == _today:
                ev["status"] = "ongoing"
            else:
                ev["status"] = "upcoming"
        except Exception:
            ev["status"] = "past"

    if not s_events:
        st.info(t("sched_no_data"))
    else:
        s_upcoming = sorted([e for e in s_events if e["status"] != "past"], key=lambda x: x["date"])
        s_past     = sorted([e for e in s_events if e["status"] == "past"],  key=lambda x: x["date"], reverse=True)

        if s_upcoming:
            _section_header(f"▶ {t('sched_upcoming_hdr')} · {len(s_upcoming)}")
            for _i, ev in enumerate(s_upcoming):
                _sejourne_row(ev, ev["status"], f"up{_i}")
        else:
            st.info(t("sched_no_upcoming"))

        if s_past:
            with st.expander(f"{t('sched_past_hdr')}（{len(s_past)}）", expanded=not s_upcoming):
                for _i, ev in enumerate(s_past):
                    _sejourne_row(ev, "past", f"pa{_i}")

    # ── 欧盟影像库缩略图浏览框（完整列表，含已并进行程的）──────────────────
    if _av_all:
        with st.expander(f"📷 {t('sched_av_hdr')}（{len(_av_all)}）", expanded=False):
            st.caption(t("sched_av_hint"))
            for _i, _it in enumerate(_av_all):
                _av_row(_it, f"box{_i}")

# ════════════════════════════════════════════════════════════════════════════
# 右栏：Gabriel Attal（手动维护）
# ════════════════════════════════════════════════════════════════════════════
with col_a:
    st.markdown(
        f'<div style="color:{ATTAL_COLOR};font-size:1.05rem;font-weight:700;'
        f'margin-bottom:0.2rem">🟡 Gabriel Attal</div>',
        unsafe_allow_html=True
    )
    st.caption("🏛️ " + t("sched_ga_src"))
    st.markdown(
        '<a href="https://lcp.fr/recherche?q=attal&f%5B0%5D=type_de_contenu%3Aepisode" '
        'target="_blank" style="color:#aaa;font-size:0.75rem;text-decoration:none">'
        '📺 ' + t("sched_lcp") + '</a>',
        unsafe_allow_html=True
    )

    try:
        a_events = get_attal_schedule()
    except Exception as _e:
        st.warning(f"{t('sched_load_err')}: {_e}")
        a_events = []
    a_events = apply_overrides(a_events, _overrides(), person="Gabriel Attal", date_key="event_date")
    today_str = date.today().isoformat()

    a_upcoming = [e for e in a_events if str(e.get("event_date",""))[:10] >= today_str]
    a_past     = sorted(
        [e for e in a_events if str(e.get("event_date",""))[:10] < today_str],
        key=lambda x: x.get("event_date",""), reverse=True
    )

    def _attal_row(ev, status: str, key_prefix: str):
        """渲染一条 Attal 行程卡片；管理员可把已发生的收入大事记，最终管理员可编辑/删除。"""
        ev_date_str = str(ev.get("event_date", ""))[:10]

        def _card():
            _event_card(ev.get("title", ""), ev_date_str,
                        ev.get("location", ""), status,
                        ATTAL_COLOR, ev.get("source_url", ""),
                        ev.get("description", ""))

        if not st.session_state.get("is_admin"):
            _card()
            return

        # AN 议会预测条目不入大事记（仅规律推测，非确定行程）
        is_an_auto = "[AN_AUTO]" in (ev.get("description") or "")
        importable = status in ("past", "ongoing") and not is_an_auto

        editable = is_super_admin()
        if not (importable or editable):
            _card()
            return

        cols = st.columns([11 - editable - importable] + [1] * (editable + importable),
                          vertical_alignment="center")
        with cols[0]:
            _card()
        if importable:
            with cols[1]:
                if st.button("⬆️", key=f"imp_{key_prefix}_{ev.get('id')}",
                             help="收入大事记", use_container_width=True):
                    _import_to_timeline({
                        "title":      ev.get("title", ""),
                        "date":       ev_date_str,
                        "location":   ev.get("location", "") or "",
                        "source_url": ev.get("source_url", "") or "",
                        "person":     "Gabriel Attal",
                        "image_url":  _desc_image(ev.get("description", "")),
                    })
        if editable:
            with cols[-1]:
                if st.button("✏️", key=f"{key_prefix}_{ev.get('id')}",
                             help="编辑 / 删除", use_container_width=True):
                    _edit_schedule("Gabriel Attal", {**ev, "date": ev_date_str,
                                                     "title": ev.get("title") or ""})

    if a_upcoming:
        _section_header(f"▶ {t('sched_upcoming_hdr')} · {len(a_upcoming)}")
        for ev in a_upcoming:
            ev_date_str = str(ev.get("event_date",""))[:10]
            try:
                delta = (date.fromisoformat(ev_date_str) - date.today()).days
            except ValueError:
                delta = 1
            _attal_row(ev, "ongoing" if delta == 0 else "upcoming", "del_attal")
    elif not a_events:
        st.info(t("sched_no_entries"))

    if a_past:
        with st.expander(f"{t('sched_past_hdr')}（{len(a_past)}）"):
            for ev in a_past:
                _attal_row(ev, "past", "del_attal_past")

    # ── 管理员：添加 Attal 行程 ──────────────────────────────
    if st.session_state.get("is_admin"):
        st.divider()
        with st.expander("➕ 添加 Attal 行程"):
            with st.form("add_attal_schedule"):
                new_title    = st.text_input("活动标题 *")
                af1, af2     = st.columns(2)
                with af1:
                    new_date     = st.date_input("日期")
                    new_location = st.text_input("地点（可选）")
                with af2:
                    new_url      = st.text_input("来源链接（可选）")
                    new_desc     = st.text_area("备注（可选）", height=68)
                if st.form_submit_button("💾 添加", use_container_width=True):
                    if new_title:
                        try:
                            get_supabase_admin().table("schedule").insert({
                                "person":      "Gabriel Attal",
                                "event_date":  str(new_date),
                                "title":       new_title,
                                "location":    new_location or "",
                                "description": new_desc or "",
                                "source_url":  new_url or "",
                            }).execute()
                            # 之前删过同一条的话，解除隐藏
                            clear_schedule_override(fingerprint("Gabriel Attal", new_date, new_title))
                            log_audit("insert", "schedule", None, new_title)
                            st.cache_data.clear()
                            st.success("✅ 已添加")
                            st.rerun()
                        except Exception as _e:
                            st.error(f"添加失败：{_e}")
                    else:
                        st.warning("请填写活动标题")
