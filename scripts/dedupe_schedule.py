"""合并 Supabase `schedule` 表里的重复行程(由 .github/workflows/dedupe_schedule.yml 调用)。

同人同日、标题相似(scripts/schedule_similarity.py,和入库/同步脚本同一套判定)的几条
只留一条。起因:playbook_to_db.py 以前只查 GA 的旧行,SS 的 Playbook 行程每跑一次就换个
措辞再插一遍(2026-12-02 的 Hollande 会面插了 8 条,2026-09-23 一条插了 5 条)。

留哪条:
  - 手动 / Telegram 截图条目([MANUAL] / [TELEGRAM])永远保留、从不删
  - 其余自动条目里留最早入库的那条(id 最小),后来换措辞重插的删掉
推测条目([AN_AUTO]/[EU_AUTO]/[EP_MAYBE]/[COUNCIL_AUTO])不碰。

环境变量:SUPABASE_URL、SUPABASE_SERVICE_KEY;SINCE / UNTIL(YYYY-MM-DD,可留空);
PERSON(留空=所有人);DRY_RUN(默认 true,只打印)。删除都记 audit_log。
只动 `schedule`:大事记那边 sync_schedule_to_events 本来就按同一套相似度合并过。
"""
import os
import sys
from datetime import datetime

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schedule_similarity import similar  # noqa: E402

PREDICTED_TAGS = ("[AN_AUTO]", "[EU_AUTO]", "[EP_MAYBE]", "[COUNCIL_AUTO]")
KEEP_TAGS = ("[MANUAL]", "[TELEGRAM]")


def _truthy(v):
    return str(v).strip().lower() in ("1", "true", "yes", "y")


def _date_ok(s):
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def clusters(rows):
    """rows 同人同日。返回 [(保留的行, [要删的行…]), …],只含有重复的组。"""
    def protected(r):
        return any(t in (r.get("description") or "") for t in KEEP_TAGS)
    # 受保护的排前面当「代表」,其余按 id 先后
    rows = sorted(rows, key=lambda r: (not protected(r), r["id"]))
    groups = []   # [[keeper, members…]]
    for r in rows:
        for g in groups:
            if any(similar(m.get("title") or "", r.get("title") or "") for m in g):
                g.append(r)
                break
        else:
            groups.append([r])
    out = []
    for g in groups:
        drop = [r for r in g[1:] if not protected(r)]
        if drop:
            out.append((g[0], drop))
    return out


def main():
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_KEY", "")
    since = os.environ.get("SINCE", "").strip()
    until = os.environ.get("UNTIL", "").strip()
    person = os.environ.get("PERSON", "").strip()
    dry_run = _truthy(os.environ.get("DRY_RUN", "true"))
    if not url or not key:
        sys.exit("缺少 SUPABASE_URL / SUPABASE_SERVICE_KEY secret。")
    for name, v in (("since", since), ("until", until)):
        if v and not _date_ok(v):
            sys.exit(f"{name} 必须是 YYYY-MM-DD,收到: {v!r}")

    hdr = {"apikey": key, "Authorization": f"Bearer {key}"}
    params = [("select", "id,person,event_date,title,description"), ("order", "id.asc")]
    if since:
        params.append(("event_date", f"gte.{since}"))
    if until:
        params.append(("event_date", f"lte.{until}"))
    if person:
        params.append(("person", f"eq.{person}"))

    rows, offset = [], 0
    while True:
        r = requests.get(f"{url}/rest/v1/schedule", headers={**hdr, "Range": f"{offset}-{offset + 999}"},
                         params=params, timeout=30)
        r.raise_for_status()
        page = r.json()
        rows += page
        if len(page) < 1000:
            break
        offset += 1000

    by_day = {}
    for row in rows:
        if not row.get("title") or any(t in (row.get("description") or "") for t in PREDICTED_TAGS):
            continue
        by_day.setdefault((row["person"], str(row["event_date"])[:10]), []).append(row)

    total = 0
    for (p, d), day_rows in sorted(by_day.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        for keeper, drop in clusters(day_rows):
            print(f"\n{d} · {p}")
            print(f"  保留 id={keeper['id']}: {keeper['title']}")
            for row in drop:
                total += 1
                print(f"  {'[dry-run] 将删除' if dry_run else '删除'} id={row['id']}: {row['title']}")
                if dry_run:
                    continue
                resp = requests.delete(f"{url}/rest/v1/schedule", headers=hdr,
                                       params={"id": f"eq.{row['id']}"}, timeout=10)
                resp.raise_for_status()
                try:
                    requests.post(f"{url}/rest/v1/audit_log",
                                  headers={**hdr, "Content-Type": "application/json",
                                           "Prefer": "return=minimal"},
                                  json={"admin_name": "重复行程合并(workflow)", "admin_role": "",
                                        "action": "delete", "table_name": "schedule",
                                        "record_id": str(row["id"]),
                                        "detail": f"重复于 id={keeper['id']} · {p} {d} {row['title']}"[:200]},
                                  timeout=10)
                except Exception:
                    pass  # 审计失败不影响删除

    print(f"\n共扫描 {len(rows)} 条,{'将删除' if dry_run else '已删除'} {total} 条重复。")
    if dry_run:
        print("dry-run 完成,未改动数据库。核对上面的列表,没问题就取消勾选 dry_run 再跑一次。")
    elif total:
        print("sejourn.ics 会在下次同步(≤15 分钟)后去掉这些重复。")


if __name__ == "__main__":
    main()
