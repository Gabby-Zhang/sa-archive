-- 手机网页访客提醒(Web Push)。在 Supabase 后台 SQL Editor 里整段运行一次即可,重复运行无害。
-- 三张表都只给 service key 用:开 RLS 且不建策略,网页端的公开 key 读不到。
create table if not exists push_subs (
  endpoint   text primary key,              -- 浏览器生成的推送地址(不含身份信息)
  p256dh     text not null,
  auth       text not null,
  topics     text[] not null default '{sa,start,digest}',   -- sa 两人同框 / start 开播前 / digest 每日简报
  created_at timestamptz default now()
);
create table if not exists push_sent (       -- 发过的提醒,防重复
  key        text primary key,
  created_at timestamptz default now()
);
create table if not exists push_config (     -- 推送签名密钥,第一次部署时自动生成
  key        text primary key,
  value      text not null
);
alter table push_subs   enable row level security;
alter table push_sent   enable row level security;
alter table push_config enable row level security;
revoke all on push_subs, push_sent, push_config from anon, authenticated;
