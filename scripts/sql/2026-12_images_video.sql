-- 图库 images 表:照片机器人收视频用的列(2026-12)。在 Supabase 后台 SQL Editor 运行一次即可,重复运行无害。
-- 视频条目:drive_url = 封面图,video_url = 压缩后的 mp4
alter table images add column if not exists video_url text;
