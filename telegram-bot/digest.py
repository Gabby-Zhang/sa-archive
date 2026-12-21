#!/usr/bin/env python3
"""
每日简报 → 手机网页(PWA):存进 daily_digest 就算发布(网页每 30 分钟同步),再用照片机器人发一份给管理员,
可以回复改稿或撤下。(原小程序方案要求先审后发;改成网页后不受小程序审核约束,2026-12 改为自动发布。)
国名自动换成国旗 emoji(🇨🇳 🇫🇷 …,见 sensitive.flagify),修改版发回来也会再换一遍。

  python3 telegram-bot/digest.py submit <summary.txt>

telegram_daily.yml 在原来那个机器人照常推送每日汇总之后调用:
  · 把汇总存进 Supabase daily_digest(day 主键,status=published,draft=final=原文)
  · 用**照片机器人**把这份发给 TELEGRAM_CHAT_ID
  · 记下这条消息的 id,管理员回复这条消息时 photo.py 能认出是哪一天

修改(在照片机器人里**回复那条消息**,由 photo.py 处理):
  发修改后的全文      → 网页换成修改版(之后再回复一次可以再改)
  发「不发」          → 从网页撤下这天的简报
  发「发布」          → 恢复原文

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
import sensitive  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
HOWTO = "已自动发布到网页。要改:回复这条消息发修改后的全文 · 「不发」从网页撤下"


def today():
    now = datetime.now(PARIS)  # 和 daily.py 一致:凌晨 4 点前算前一天
    return (now.date() - timedelta(days=1) if now.hour < 4 else now.date()).isoformat()


def submit(path):
    # 国名先换成国旗 emoji(sensitive.flagify),消息里看到的就是网页上显示的样子
    draft = sensitive.flagify(pathlib.Path(path).read_text().strip())
    if not draft:
        sys.exit("汇总是空的,不存草稿")
    day = today()
    sb.insert("daily_digest", {"day": day, "draft": draft, "status": "published", "final": draft,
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
        print("::warning::简报超过一条消息的长度,Telegram 里被截断了(库里和网页上是全文)")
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
