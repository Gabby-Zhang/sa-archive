-- 图库 images 表:小程序同步用的新列(2026-12)。在 Supabase 后台 SQL Editor 里整段运行一次即可,重复运行无害。
alter table images add column if not exists miniapp  boolean default false;  -- 是否同步到微信小程序
alter table images add column if not exists credit   text;                   -- 图片来源署名(© European Union / @gabrielattal …)
alter table images add column if not exists tg_msg   text;                   -- 照片机器人:<chat_id>:<消息 id>,撤回/修改用
alter table images add column if not exists tg_group text;                   -- 照片机器人:Telegram 相册 media_group_id
create index if not exists images_tg_msg_idx   on images (tg_msg);
create index if not exists images_tg_group_idx on images (tg_group);
