"""每日简报审核:telegram_daily 每晚存草稿,最终管理员在这里删改,点「发布」才会上手机网页。"""
from datetime import date, datetime, timezone

import streamlit as st
from utils.auth import admin_sidebar, is_super_admin
from utils.database import get_digests, update_digest

admin_sidebar()

st.title("📝 每日简报")
st.caption("每晚自动写好草稿，你看过、改过，点「发布」才会出现在手机网页（最多约 30 分钟后更新）")

if not is_super_admin():
    st.warning("🔒 此页面仅最终管理员可见。")
    st.stop()

STATUS = {"pending": "🕓 待审核", "published": "✅ 已发布", "rejected": "🚫 不发"}

try:
    rows = get_digests()
except Exception as e:
    st.error(f"读取失败：{e}")
    st.info("如果提示找不到 daily_digest 表：到 Supabase 后台 SQL Editor 把 "
            "`scripts/sql/2026-12_images_miniapp.sql` 整段运行一次。")
    st.stop()

if not rows:
    st.info("还没有简报。每天晚上的汇总写好后会出现在这里。")
    st.stop()

if msg := st.session_state.pop("_digest_msg", None):
    st.success(msg)

by_day = {str(r["day"])[:10]: r for r in rows}
day = st.selectbox("日期", list(by_day),
                   format_func=lambda d: f"{d}（周{'一二三四五六日'[date.fromisoformat(d).weekday()]}）"
                                         f" {STATUS.get(by_day[d].get('status'), '')}")
row = by_day[day]
status = row.get("status")
text = row.get("final") or row.get("draft") or ""
published = status == "published"


def _save(data: dict, detail: str, msg: str):
    try:
        update_digest(day, data, f"简报 {detail}")
    except Exception as e:
        st.error(f"保存失败：{e}")
        return
    st.session_state["_digest_msg"] = f"{msg}（{day}）"
    st.rerun()


def _publish_data(final: str) -> dict:
    return {"final": final, "status": "published",
            "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


st.markdown(f"**状态：{STATUS.get(status, status)}**"
            + ("　改动保存后会直接更新网页上的版本。" if published else ""))

# ── 快速删行:勾掉有错的几行就行 ──
lines = text.split("\n")
with st.expander("✂️ 只想删几行？勾选后删除", expanded=not published):
    # key 带内容哈希:删完之后行号变了,旧的勾选不能落到别的行上
    drop = {i for i, ln in enumerate(lines) if ln.strip()
            and st.checkbox(ln.strip().replace("[", "\\["), key=f"dg_{day}_{hash(text)}_{i}")}
    if st.button(f"🗑️ 删除勾选的 {len(drop)} 行", disabled=not drop, use_container_width=True):
        kept = "\n".join(ln for i, ln in enumerate(lines) if i not in drop).strip()
        if kept:
            _save({"final": kept}, f"删除 {len(drop)} 行", f"✂️ 已删除 {len(drop)} 行")
        else:
            st.warning("全删光了，直接点下面的「不发」就行")

# ── 改文字 / 发布 ──
with st.form(f"digest_{day}_{hash(text)}"):
    edited = st.text_area("全文（可直接改）", value=text, height=420).strip()
    c1, c2, c3 = st.columns(3)
    pub  = c1.form_submit_button("✅ 更新网页" if published else "✅ 发布", type="primary",
                                 use_container_width=True)
    keep = c2.form_submit_button("💾 只存草稿", use_container_width=True, disabled=published)
    rej  = c3.form_submit_button("🚫 从网页撤下" if published else "🚫 不发", use_container_width=True)

if (pub or keep) and not edited:
    st.warning("内容是空的")
elif pub:
    _save(_publish_data(edited), "发布", "✅ 已发布")
elif keep:
    _save({"final": edited, "status": "pending"}, "存草稿", "💾 草稿已保存，还没发布")
elif rej:
    _save({"status": "rejected"}, "不发", "🚫 已标记为不发")

if row.get("final") and row["final"] != row.get("draft"):
    with st.expander("查看自动写的原稿"):
        st.text(row.get("draft") or "")
