-- 图库 images 表:小程序同步用的新列(2026-12)。在 Supabase 后台 SQL Editor 里整段运行一次即可,重复运行无害。
alter table images add column if not exists miniapp  boolean default false;  -- 是否同步到微信小程序
alter table images add column if not exists credit   text;                   -- 图片来源署名(© European Union / @gabrielattal …)
alter table images add column if not exists tg_msg   text;                   -- 照片机器人:<chat_id>:<消息 id>,撤回/修改用
alter table images add column if not exists tg_group text;                   -- 照片机器人:Telegram 相册 media_group_id
create index if not exists images_tg_msg_idx   on images (tg_msg);
create index if not exists images_tg_group_idx on images (tg_group);
alter table images add column if not exists album    text;                   -- 标签,可多个、空格隔开(照片机器人说明里的 #标签,如 "dump volta")
create index if not exists images_album_idx on images (album);

-- 每日简报:telegram_daily 写好汇总后存草稿,管理员在小程序机器人里审核(发布 / 改后发布 / 不发),小程序只同步 status = 'published'
create table if not exists daily_digest (
  day          date primary key,
  draft        text not null,          -- Claude 写的原文
  final        text,                   -- 发布的版本(原文或管理员修改版)
  status       text not null default 'pending',   -- pending / published / rejected
  tg_msg       text,                   -- 审核消息 <chat_id>:<消息 id>,逗号分隔
  created_at   timestamptz default now(),
  published_at timestamptz
);
