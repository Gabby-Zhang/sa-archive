#!/usr/bin/env python3
"""
每日简报 → 小程序:先存草稿、发给管理员审核,审核通过才算发布(小程序只同步已发布的)。
国名自动换成国旗 emoji(🇨🇳 🇫🇷 …,见 sensitive.flagify),修改版发回来也会再换一遍。

  python3 telegram-bot/digest.py submit <summary.txt>

telegram_daily.yml 在原来那个机器人照常推送每日汇总之后调用:
  · 把汇总存进 Supabase daily_digest(day 主键,status=pending,draft=原文)
  · 用**小程序机器人**(照片机器人那个)把草稿发给 TELEGRAM_CHAT_ID,顶部标出命中的敏感词
  · 记下草稿消息的 id,管理员回复这条消息时 photo.py 能认出是在审哪一天

审核(在小程序机器人里**回复草稿那条消息**,由 photo.py 处理):
  发「发布」          → 原文发布
  发修改后的全文      → 按修改版发布(之后再回复一次可以再改)
  发「不发」          → 这天不进小程序

没配 TELEGRAM_PHOTO_BOT_TOKEN 时只存草稿、不发审核消息(打 warning,不让每日汇总失败)。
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
HOWTO = "回复这条消息:「发布」原样发布 · 发修改后的全文就按修改版发布 · 「不发」这天不进小程序"


def today():
    now = datetime.now(PARIS)  # 和 daily.py 一致:凌晨 4 点前算前一天
    return (now.date() - timedelta(days=1) if now.hour < 4 else now.date()).isoformat()


def submit(path):
    # 国名先换成国旗 emoji(sensitive.flagify),审核时看到的就是小程序上会显示的样子
    draft = sensitive.flagify(pathlib.Path(path).read_text().strip())
    if not draft:
        sys.exit("汇总是空的,不存草稿")
    day = today()
    sb.insert("daily_digest", {"day": day, "draft": draft, "status": "pending", "final": None},
              upsert_on="day")

    token = os.environ.get("TELEGRAM_PHOTO_BOT_TOKEN", "").strip()
    chats = [c.strip() for c in os.environ.get("TELEGRAM_CHAT_ID", "").split(",") if c.strip()]
    if not token or not chats:
        print("::warning::没配 TELEGRAM_PHOTO_BOT_TOKEN / TELEGRAM_CHAT_ID,草稿已存但没发审核消息")
        return
    os.environ["TELEGRAM_BOT_TOKEN"] = token  # tg.py 读这个变量;这里要用小程序机器人发
    import tg  # noqa: E402

    found = sensitive.hits(draft)
    head = f"📝 {day} 小程序简报草稿(未发布)\n"
    head += f"⚠️ 含敏感词:{'、'.join(found)}\n" if found else "未发现敏感词\n"
    head += HOWTO + "\n\n"
    ids = []
    for chat in chats:
        sent = tg._api("sendMessage", {"chat_id": chat, "text": (head + draft)[:4096],
                                       "link_preview_options": {"is_disabled": True}})
        ids.append(f"{chat}:{sent['message_id']}")
    # 汇总超长被截断时提醒一下:回复全文修改时以你粘贴的为准
    if len(head + draft) > 4096:
        print("::warning::草稿超过一条消息的长度,审核消息里被截断了(库里存的是全文)")
    import requests
    requests.patch(f"{sb.URL}/rest/v1/daily_digest", params={"day": f"eq.{day}"},
                   json={"tg_msg": ",".join(ids)}, timeout=30,
                   headers={**sb.HDR, "Content-Type": "application/json"}).raise_for_status()
    print(f"草稿已发审核:{day}" + (f"(敏感词 {found})" if found else ""))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "submit":
        submit(sys.argv[2])
    else:
        sys.exit(__doc__)
