# Telegram 行程截图机器人

手机(任何品牌)把 GA / SS 的行程截图或一句话**分享给 Telegram 机器人**,约 1–2 分钟后
自动入库 `schedule` 表,机器人回复入库结果。截图本身也存进图床,行程日历卡片上显示缩略图,收入大事记时一并带过去。行程日历显示「📱 截图」徽章,ssga-news-monitor
邮件 Agenda 照常读到。**它只是多一个入口**:新闻抽取、ICS 官方日历、Playbook 等原有来源都照跑。

```
手机 → Telegram 机器人 → Cloudflare Worker(worker.js,校验白名单)
     → GitHub repository_dispatch → .github/workflows/telegram_ingest.yml
     → tg.py fetch 下载图片 → headless claude 按 SKILL_ci.md 解析
     → scripts/screenshot_to_db.py 入库(或 photo_to_gallery.py 进图库)
     → tg.py reply 回复「✅ 行程 10/28 · Gabriel Attal · …」
```

| 文件 | 作用 |
|---|---|
| `worker.js` | Cloudflare Worker:收 Telegram webhook、白名单、触发 GitHub |
| `run_ci.sh` | workflow 主脚本:取消息 → claude 解析入库(重试 3 次)→ 回复;失败也回复 |
| `SKILL_ci.md` | 给 claude 的解析规则(人物、日期推断、标题格式、`[TELEGRAM]` 标签) |
| `tg.py` | 下载 Telegram 图片 / 发回复(纯标准库) |
| `undo.py` | 「撤回」命令:记录每条消息写入了哪些行,按清单删除 |

## 一次性部署(按顺序)

**⚠️ `repository_dispatch` 只认默认分支(main)上的 workflow,要先把这些文件合并到 main。**

1. **建机器人**:Telegram 搜 `@BotFather` → `/newbot` → 起名 → 拿到 token(形如 `123456:ABC…`)。
   建议再发 `/setprivacy` 设 Enable、`/setjoingroups` 设 Disable。
2. **GitHub token**:GitHub → Settings → Developer settings → Fine-grained tokens → Generate:
   Repository access 只选 `sa-archive`;Permissions → Repository → **Contents: Read and write**
   (触发 repository_dispatch 需要这个)。有效期选最长,记下过期日。
3. **sa-archive 的 Actions secrets** 新增 `TELEGRAM_BOT_TOKEN`(第 1 步的 token)。
   `SUPABASE_*`、`CLAUDE_CODE_OAUTH_TOKEN` 已有,和 Playbook 入库共用。
4. **Cloudflare Worker**:dash.cloudflare.com 注册(免费)→ Workers & Pages → Create → Worker →
   起名(如 `sa-archive-tg`)→ Deploy → Edit code,把 `worker.js` 全文粘进去 → Deploy。
   然后 Settings → Variables and Secrets,逐个加(类型选 **Secret**):
   - `TELEGRAM_BOT_TOKEN`:第 1 步的 token
   - `TELEGRAM_WEBHOOK_SECRET`:自己编一串字母数字(如 32 位随机串),第 5 步要用
   - `GITHUB_TOKEN`:第 2 步的 token
   - `GITHUB_REPO`:`Gabby-Zhang/sa-archive`
   - `ALLOWED_USER_IDS`:先随便填 `0`,第 6 步再改
5. **把 webhook 指到 Worker**:浏览器打开 `https://<worker名>.<你的子域>.workers.dev/setup`,
   Worker 用自己存的 token/secret 调 setWebhook,返回 `{"ok": true, ...}` 即成功。
   之后随时可开 `/status` 查看 webhook 状态(`last_error_message` 等,不含 token)。
   **本地连不上 api.telegram.org 时**(`/setup` 报 504/超时):改跑 Actions → "Telegram bot setup",
   填 webhook secret 后运行,由 GitHub 的服务器去设置;secret 留空则只查看状态。
6. **加白名单**:Telegram 里给机器人发 `/id`,它回你的用户 ID → 填进 Worker 的
   `ALLOWED_USER_IDS`(多个管理员逗号分隔)。
7. **测试**:发一张行程截图 → 先回「📥 收到」→ 1–2 分钟后回入库结果。

## 用法

- 截图 → 分享 → Telegram → 机器人。三星分享菜单会记住常用对象。
- **什么都能丢**:行程截图、新闻链接、新闻截图、两人照片、一句话。Claude 判断存到哪:
  行程 → `schedule`;新闻 → `news`;两人互动/关系/重大的事 → `events`(大事记,中文标题);
  没行程信息的照片 → 图库。一条消息可以同时存多处(如同框新闻 → 新闻 + 大事记)。
- 想指定存哪,在说明里写「行程」「新闻」「大事记」「图库」即可;也可补日期(「这是 29 号的」)。
- 纯文字也行:`GA 明早 8h20 France Inter`。
- 相册一次发多张 = 每张各跑一次,互不影响。
- **发错了 / 重复了 → 撤回**(`undo.py`,不经 claude,约 30 秒):
  - **回复**(左滑)你发的那条消息、或机器人回的「✅ …」结果,发 `撤回` → 那条消息存进去的东西全部删掉
  - 直接发 `撤回`(不回复任何消息)→ 撤回**最近一条**有入库的消息(回复里会写是几点发的那条)
  - `撤回 行程` / `撤回 新闻` / `撤回 大事记` / `撤回 图库` → 只撤那一类,其余保留
  - 行程已经被同步进大事记的,那条一起删;整条消息全撤回时截图图片也删掉。每次删除记 `audit_log`(`Telegram 撤回`)
  - 别回复「📥 收到」那条(它不知道对应哪条);刚发出还在解析中时,等结果回来再撤回
  - 撤回功能上线(2026-11-07)前的消息:**截图类**按图片名里的消息 id 也能撤回;**纯文字**的找不到记录,
    去网站手动删(行程:Actions → "Delete schedule entry (manual)")
  - 原理:每次入库把新写入行的 id 记进 `profile_items`(section `tg_ledger`,key=`<chat_id>:<消息 id>`);本来就存在的新闻不记,撤回不会误删

## 机器人还会主动推给你

| 内容 | workflow | 时间 |
|---|---|---|
| 任一 workflow 失败 → ⚠️ + run 链接 | `telegram_alerts.yml`(ssga-news-monitor、sejourn-calendar 各有一份) | 失败时 |
| 新动态:SS / GA / S&A 新闻全推;新行程;photo-monitor 发现的新照片(各大图库,SS+GA,单独一条带预览图)(标题自动译成中文,下面附原文链接) | `telegram_push.yml` → `push.py` | 每 30 分钟 |
| 每日汇总(Claude 写的中文汇总) | `telegram_daily.yml` → `daily.py` + `SKILL_daily.md` | 每天伦敦 20:13(cron-job.org) |

- 实时推送的去重记在 `profile_items`(person=S&A, section=`tg_push_seen`);第一次运行只发「已启动」,不刷屏
- 推送对象是 Actions secret `TELEGRAM_CHAT_ID`(你的 Telegram 用户 ID,逗号分隔可多人)

## 排查

- **没回「📥 收到」** → Worker 没收到或挂了:打开 Worker 的 `/status`
  看 `last_error_message`;Cloudflare 后台 Worker → Logs 看实时日志。
- **回「⚠️ 没转出去(GitHub 401/403/404)」** → `GITHUB_TOKEN` 过期/权限不对,或 workflow 还没合并到 main。
- **回了「📥 收到」但迟迟没有结果** → 看 Actions → "Telegram screenshot ingest" 的 run;
  脚本失败会主动回「⚠️ 处理失败」+ run 链接,完全没反应多半是 run 根本没被触发(同上一条)。
- **凭证会过期**:`GITHUB_TOKEN`(你设的有效期)、`CLAUDE_CODE_OAUTH_TOKEN`(约一年,和 Playbook 共用)。

## 照片机器人(第二个机器人,2026-12 加)

**只收照片**:把扒到的照片(老塔 ins、欧委会照片……)发给它 → 存进图库 `images`,标 `miniapp = true`,
存完自动重新部署手机网页(PWA),几分钟后相册里就能看到。和上面的行程截图机器人分开,**不经 claude**,几秒钟就好;每日汇总、实时推送仍走原来那个机器人。

```
手机 → 照片机器人 → Cloudflare Worker(同一份 worker.js,DISPATCH_EVENT=telegram_photo)
     → repository_dispatch → .github/workflows/telegram_photo.yml → photo.py
     → Storage gallery/miniapp/ + images 表 → 照片上点 👌(带说明的那张另回一句结果)
```

### 部署(一次性)

1. **Supabase 建列**:后台 SQL Editor 运行 `scripts/sql/2026-12_images_miniapp.sql` 和 `scripts/sql/2026-12_images_video.sql`(重复运行无害)。
2. **建机器人**:@BotFather → `/newbot`,拿 token。
3. **GitHub secret**:sa-archive → Settings → Secrets → Actions 新增 `TELEGRAM_PHOTO_BOT_TOKEN`。
4. **第二个 Cloudflare Worker**(如 `sa-archive-photo`):代码粘同一份 `worker.js`;变量同上面第 4 步
   (`TELEGRAM_BOT_TOKEN` 填**照片机器人**的 token、`TELEGRAM_WEBHOOK_SECRET` 另编一串、`GITHUB_TOKEN`/`GITHUB_REPO` 可复用),
   **再加一个 `DISPATCH_EVENT` = `telegram_photo`**。然后开 `/setup`、发 `/id`、填 `ALLOWED_USER_IDS`,同上。
5. 合并到 main 后(`repository_dispatch` 只认 main),发一张照片测试:先出 👀,几秒后变 👌。

### 用法

- 发照片,可以一次一组。说明可写可不写,能认出:
  - **人物**:老塔 / 阿塔尔 / GA → Gabriel Attal;塞若内 / SS → Stéphane Séjourné;两人 / 同框 / S&A(或两人都提到)→ S&A;
    `@gabrielattal` 这种官方账号也能直接认出是谁
  - **来源**:`@账号`、欧委会 / EC / EU → `© European Union`、欧洲议会 / EP → `© European Union – EP`、或「来源:xxx」(写在最后或单独一行)
  - **日期**:`2026-12-03` / `12.03` / `12月3日`;不写用转发原消息的日期,再不行用发送日
  - **合集**:`#标签`(不带空格,如 `#2026-11dump`)。同一个标签的照片归进同一个相册——ins 每月 dump 超过 10 张就分几次发,标签写一样即可
  - 其余文字当图片说明。一组图只要有一张带说明,整组都按它存
- 认不出人物 → 存为「待定」并提醒;**回复那张照片**发「老塔」之类就改好(整组一起改)。回复照片发其它说明也能改来源/日期/说明
- **视频**:20MB 以内(Telegram 机器人的下载上限)。存之前压成 720p,一分钟最多约 12MB;回复会报图库已用多少空间,用到 90% 就不再收视频。
  上限按 Supabase 免费版 1GB 算,升级了就改 `photo.py` 的 `LIMIT_MB`。第一次用之前先跑 `scripts/sql/2026-12_images_video.sql`,并把新版 `worker.js` 粘进照片机器人的 Worker
- **撤回**:回复照片发「撤回」删这张、「撤回 整组」删整组;不回复直接发「撤回」删最近一张
- 存进去的照片在网站「🖼️ 图库」里也看得到(带「📱 网页相册」标记),管理员可在那里逐张切换「放进网页相册」;
  **「私下照片」分类永远不进小程序**

### 每日简报 → 手机网页

每天晚上原来那个机器人照常发每日汇总。同时 `digest.py` 把汇总存成**草稿**(`daily_digest`，`status=pending`)，**你发布了才会上手机网页**(最多约 30 分钟后显示)。

审核在档案馆后台侧边栏「📝 每日简报审核」(仅最终管理员)：勾选有错的行直接删、改文字、发布或不发。

也可以在照片机器人里**回复「📝 网页简报」那条消息**：

- 发「发布」→ 上网页(有修改版就用修改版)。
- 发改好的全文 → 存成修改版，再回「发布」才上网页；已经发布的会直接更新。
- 发「不发」→ 不上网页，已发布的撤下。

国名保持正常文字，不换国旗 emoji(2026-12 起)。

(2026-12-22 起先审后发；之前短暂用过自动发布，因为汇总常有错改回审核。)
