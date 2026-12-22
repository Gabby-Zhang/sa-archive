"""
手机网页的访客提醒(Web Push)。pwa_deploy.yml 每次部署成功后跑 `python3 pwa/visitor_push.py`,
内容直接取刚生成的 site/data.json,所以和网页上看到的一致(推测条目、管理员删掉的都不会推)。

三种提醒(访客自己勾选):
  sa      两人大事记新增一条(只推 7 天内发生的,补录旧事不打扰)
  start   节目 / 活动开始前:标题里写了时间(18h、8h30、20:15,巴黎时间)的行程,开始前 45 分钟内推一次
          (部署约每 30 分钟一次,实际大约提前 15~45 分钟)
  digest  每日简报

防重复:发过的记进 push_sent;sa / digest 第一次运行只记不发。先记再发,宁可漏一条也不重复打扰。
签名密钥(VAPID)第一次用时自动生成,存 push_config(只有 service key 读得到;**别加进 backup_tables**,
本仓库公开,备份 artifact 别人能下载)。表见 scripts/sql/2026-12_push.sql,没建表时网页不显示提醒开关。
"""
import base64
import json
import pathlib
import re
import sys
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "telegram-bot"))
import sb          # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
SITE = "https://sa-archive.pages.dev"
WHO = {"ss": "塞若内", "ga": "阿塔尔", "sa": "两人"}
LEAD = timedelta(minutes=45)
_TIME = re.compile(r"(?<![\d:.,/])([01]?\d|2[0-3])\s?(?:[hH]([0-5]\d)?|[::]([0-5]\d))(?![\w:])")


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _config():
    return {r["key"]: r["value"] for r in sb.get_all("push_config", {"select": "key,value"})}


def public_key():
    """给 build_data 用:返回 VAPID 公钥,没有就生成一对。没建表等任何问题返回 ""(网页就不显示提醒)。"""
    try:
        cfg = _config()
        if "vapid_public" not in cfg or "vapid_private" not in cfg:
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
            k = ec.generate_private_key(ec.SECP256R1())
            pub = _b64(k.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint))
            prv = _b64(k.private_numbers().private_value.to_bytes(32, "big"))
            sb.insert("push_config", [{"key": "vapid_public", "value": pub}, {"key": "vapid_private", "value": prv}])
            print("已生成推送密钥")
            return pub
        return cfg["vapid_public"]
    except Exception as e:
        print(f"⚠️ 访客提醒未启用({type(e).__name__};多半是 scripts/sql/2026-12_push.sql 还没跑)")
        return ""


def start_time(title):
    """标题里的开始时间;6 点前的多半是时长(「2h de débat」),不算。"""
    for m in _TIME.finditer(title or ""):
        h = int(m[1])
        if h >= 6:
            return time(h, int(m[2] or m[3] or 0))
    return None


def messages(data, now):
    """返回 [(key, topic, payload, ttl 秒)],未去重。"""
    out = []
    today = now.date()
    for m in data.get("moments", []):
        if today - timedelta(days=7) <= date.fromisoformat(m["date"]) <= today:
            out.append((f"sa:{m['id']}", "sa", {"title": "💞 两人有新动态", "body": m["title"][:120],
                                                "url": "#events", "tag": f"sa-{m['id']}"}, 86400))
    for e in data.get("schedule", []):
        t = start_time(e.get("orig") or e["title"])
        if not t:
            continue
        begin = datetime.combine(date.fromisoformat(e["date"]), t, PARIS)
        if timedelta(0) < begin - now <= LEAD:
            out.append((f"start:{e['p']}:{e['date']}:{t:%H%M}", "start",
                        {"title": f"⏰ {WHO.get(e['p'], '')} · 巴黎时间 {t:%H:%M} 开始", "body": e["title"][:120],
                         "url": e.get("url") or "#sched", "tag": f"start-{e['p']}-{e['date']}-{t:%H%M}"},
                        int((begin - now).total_seconds())))
    for d in data.get("digests", [])[:1]:
        if date.fromisoformat(d["day"]) >= today - timedelta(days=1):
            lines = [x.strip() for x in d["text"].splitlines() if x.strip()]
            body = " ".join(lines[1:] if len(lines) > 1 and "汇总" in lines[0] else lines)
            out.append((f"digest:{d['day']}", "digest",
                        {"title": f"📋 每日简报 · {d['day'][5:].replace('-', '/')}", "body": body[:120],
                         "url": "#digest", "tag": f"digest-{d['day']}"}, 43200))
    return out


def send(sub, payload, private, ttl):
    """发一条;返回 "ok" / "gone"(对方已关闭或卸载)/ "fail"。日志公开,不打印推送地址。"""
    from pywebpush import WebPushException, webpush
    try:
        webpush({"endpoint": sub["endpoint"], "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]}},
                json.dumps(payload, ensure_ascii=False), vapid_private_key=private,
                vapid_claims={"sub": SITE}, ttl=ttl, timeout=10)
        return "ok"
    except WebPushException as e:
        code = getattr(e.response, "status_code", None)
        if code in (404, 410):
            return "gone"
        print(f"  发送失败:HTTP {code}")
    except Exception as e:
        print(f"  发送失败:{type(e).__name__}")
    return "fail"


def main():
    data = json.loads((ROOT / "site" / "data.json").read_text("utf-8"))
    if not data.get("push_key"):
        print("访客提醒未启用,跳过")
        return
    sent = {r["key"] for r in sb.get_all("push_sent", {"select": "key"})}
    msgs = [m for m in messages(data, datetime.now(PARIS)) if m[0] not in sent]
    for topic in ("sa", "digest"):
        if f"init:{topic}" not in sent:      # 第一次:现有内容只记不发
            old = [m for m in msgs if m[1] == topic]
            sb.insert("push_sent", [{"key": k} for k in [f"init:{topic}"] + [m[0] for m in old]])
            msgs = [m for m in msgs if m[1] != topic]
    if not msgs:
        print("没有新提醒")
        return
    sb.insert("push_sent", [{"key": m[0]} for m in msgs])
    subs = sb.get_all("push_subs", {"select": "endpoint,p256dh,auth,topics", "order": "endpoint"})
    private = _config()["vapid_private"]

    from concurrent.futures import ThreadPoolExecutor
    gone = set()
    for key, topic, payload, ttl in msgs:
        to = [s for s in subs if topic in (s.get("topics") or []) and s["endpoint"] not in gone]
        with ThreadPoolExecutor(10) as ex:
            res = list(ex.map(lambda s: send(s, payload, private, ttl), to))
        gone |= {s["endpoint"] for s, r in zip(to, res) if r == "gone"}
        print(f"{key}:发出 {res.count('ok')}/{len(to)}")
    for ep in gone:
        sb.delete("push_subs", {"endpoint": f"eq.{ep}"})
    if gone:
        print(f"清理已失效的订阅 {len(gone)} 个")


if __name__ == "__main__":
    main()
