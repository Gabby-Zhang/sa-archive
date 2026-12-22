#!/usr/bin/env python3
"""
每日简报 → 手机网页(PWA):存进 daily_digest 就算发布,管理员发现错了事后删改或撤下(2026-12-22 用户确认:不用先审)。
国名保持正常文字(2026-12 起不再换国旗 emoji)。

  python3 telegram-bot/digest.py submit <summary.txt>

telegram_daily.yml 在原来那个机器人照常推送每日汇总之后调用:
  · 把汇总存进 Supabase daily_digest(day 主键,status=published);当天已被管理员改过/撤下的不覆盖
  · 用**照片机器人**把这份发给 TELEGRAM_CHAT_ID
  · 记下这条消息的 id,管理员回复这条消息时 photo.py 能认出是哪一天

事后修改有两个地方,二选一:
  · 档案馆后台「📝 每日简报」页(仅最终管理员):勾选删行 / 改文字 / 撤下 / 重新发布
  · 在照片机器人里**回复那条消息**(photo.py 处理):改后的全文 /「不发」撤下 /「发布」重新上

没配 TELEGRAM_PHOTO_BOT_TOKEN 时只存库、不发消息(打 warning,不让每日汇总失败)。
环境变量:TELEGRAM_PHOTO_BOT_TOKEN、TELEGRAM_CHAT_ID、SUPABASE_URL、SUPABASE_SERVICE_KEY
"""
import os
import pathlib
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sb  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
HOWTO = ("已自动发布到网页。有错去档案馆后台「每日简报」勾行删除;"
         "或回复这条消息:发修改后的全文 · 「不发」从网页撤下")


def today():
    now = datetime.now(PARIS)  # 和 daily.py 一致:凌晨 4 点前算前一天
    return (now.date() - timedelta(days=1) if now.hour < 4 else now.date()).isoformat()


def submit(path):
    draft = pathlib.Path(path).read_text().strip()
    if not draft:
        sys.exit("汇总是空的,不存草稿")
    day = today()
    old = sb.get_all("daily_digest", {"select": "status,draft,final", "day": f"eq.{day}"})
    if old and (old[0].get("status") == "rejected" or (old[0].get("final") or old[0]["draft"]) != old[0]["draft"]):
        print(f"{day} 的简报已被改过/撤下,重跑不覆盖")
        return
    sb.insert("daily_digest", {"day": day, "draft": draft, "final": draft, "status": "published",
                                "published_at": datetime.utcnow().isoformat(timespec="seconds") + "Z"},
              upsert_on="day")

    token = os.environ.get("TELEGRAM_PHOTO_BOT_TOKEN", "").strip()
    chats = [c.strip() for c in os.environ.get("TELEGRAM_CHAT_ID", "").split(",") if c.strip()]
    if not token or not chats:
        print("::warning::没配 TELEGRAM_PHOTO_BOT_TOKEN / TELEGRAM_CHAT_ID,简报已存库(网页会显示)但没发 Telegram")
        return
    os.environ["TELEGRAM_BOT_TOKEN"] = token  # tg.py 读这个变量;这里要用小程序机器人发
    import tg  # noqa: E402

    head = f"📝 {day} 网页简报\n" + HOWTO + "\n\n"
    ids = []
    for chat in chats:
        sent = tg._api("sendMessage", {"chat_id": chat, "text": (head + draft)[:4096],
                                       "link_preview_options": {"is_disabled": True}})
        ids.append(f"{chat}:{sent['message_id']}")
    # 汇总超长被截断时提醒一下:回复全文修改时以你粘贴的为准
    if len(head + draft) > 4096:
        print("::warning::简报超过一条消息的长度,Telegram 里被截断了(库里是全文,改长稿请用后台页面)")
    import requests
    requests.patch(f"{sb.URL}/rest/v1/daily_digest", params={"day": f"eq.{day}"},
                   json={"tg_msg": ",".join(ids)}, timeout=30,
                   headers={**sb.HDR, "Content-Type": "application/json"}).raise_for_status()
    print(f"简报已发布并发到 Telegram:{day}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "submit":
        submit(sys.argv[2])
    else:
        sys.exit(__doc__)
