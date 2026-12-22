"""
行程的人工修正(最终管理员在「📆 行程日历」页点 ✏️ / 🗑️ 时写入)。

为什么需要:SS 的官方日历条目来自 sejourn.ics(每小时重新生成,改不了源文件);schedule 表里自动抽取的条目
([PLAYBOOK]/[NEWS_AUTO] 等)改了日期/标题或删掉后,抽取任务重跑可能又按原样写回来。
所以把「原条目 → 改成什么 / 隐藏」记在 profile_items(person=S&A, section=schedule_override),
行程日历页、手机网页、大事记同步、每日汇总读行程时都套用一遍。

  key   = fingerprint(人, 原日期, 原标题)
  value = JSON:{"date","title","person"(原条目), "hide": bool, "to": {"date","title","location"}}
    · hide=true 有 to:schedule 表的行已直接改掉,原样的副本再冒出来就隐藏
    · hide=true 无 to:已删除
    · hide=false     :ICS 条目,显示时换成 to 的内容

本文件不依赖 streamlit / requests,网页和 scripts 都能 import。
"""
import hashlib
import json
import re

PERSON, SECTION = "S&A", "schedule_override"
# 管理员自己发/填的条目不受「隐藏原样副本」影响:删掉后又重新发一次,就该显示
_MANUAL = ("[TELEGRAM]", "[MANUAL]")


def fingerprint(person, day, title):
    norm = re.sub(r"[\W_]+", "", (title or "").lower())
    return hashlib.md5(f"{person}|{str(day or '')[:10]}|{norm}".encode()).hexdigest()


def parse(rows):
    """profile_items 的行 → {key: value dict};坏掉的行跳过。"""
    out = {}
    for r in rows or []:
        try:
            v = json.loads(r.get("value") or "")
        except ValueError:
            continue
        if isinstance(v, dict):
            out[r.get("key")] = v
    return out


def make(person, day, title, hide, to=None):
    """返回 (key, value 字符串)。"""
    v = {"person": person, "date": str(day)[:10], "title": title, "hide": bool(hide)}
    if to:
        v["to"] = to
    return fingerprint(person, day, title), json.dumps(v, ensure_ascii=False)


def apply(events, overrides, person=None, date_key="date"):
    """套用修正,返回新列表。person 给定时所有条目都算这个人的,否则读条目自己的 person。
    被改过的条目带 `_orig`=(原日期, 原标题),再次编辑时据此更新同一条修正。"""
    if not overrides:
        return list(events)
    out = []
    for e in events:
        day, title = str(e.get(date_key) or "")[:10], e.get("title") or ""
        o = overrides.get(fingerprint(person or e.get("person"), day, title))
        if not o:
            out.append(e)
        elif o.get("hide"):
            if any(t in (e.get("description") or "") for t in _MANUAL):
                out.append(e)
        else:
            to = o.get("to") or {}
            out.append({**e, date_key: to.get("date") or day, "title": to.get("title") or title,
                        "location": to.get("location", e.get("location") or ""), "_orig": (day, title)})
    return out
