# S&A 档案馆 (sa-archive)

关于 Stéphane Séjourné (SS) 和 Gabriel Attal (GA) 的中文粉丝档案站。核心是记录两人的关系与互动,政治/新闻内容是辅助背景。Streamlit 多页应用,部署在 Streamlit Cloud,数据存 Supabase。

## 常用命令

```bash
streamlit run app.py        # 本地启动(http://localhost:8501)
pip install -r requirements.txt
```

没有测试套件;改完靠本地跑起来肉眼验证。推送到 GitHub 后 Streamlit Cloud 自动重新部署。

## 目录结构

- `app.py` — 入口:页面配置 + 全局 CSS(主题变量、中文字形缩放、手机端适配) + 侧边栏导航。改全站样式在这里。**侧边栏顺序由 app.py 里的 `st.navigation([...])` 列表决定**,改顺序就调这个列表,文件名里的数字前缀只是历史命名、不再决定顺序
- `data/` — 进 git 的静态数据(目前只有 `sejourne_missions.json`,出差地图页用)
- `app_pages/` — 各页面,文件名格式 `序号_emoji_中文名.py`。**目录刻意不叫 `pages/`**:否则 Streamlit 会按文件名再自动生成一份导航菜单,和 `st.navigation` 手写的顺序/名字冲突(表现为顺序乱、名字变成文件名)。`13_🧾_操作记录` 仅在 `is_super_admin()` 时才加入导航
- `utils/` — 共享模块:
  - `database.py` — Supabase 客户端和查询封装(所有页面共用);含审计日志 `log_audit`/`get_audit_log`,且 `add_event`/`update_event`/`delete_event` 内部已自动记日志(调用方别再重复记一次)
  - `i18n.py` — 中/法双语文案,`t()` 函数
  - `auth.py` — 访问鉴权
  - `ui.py` — 共享 UI 组件(卡片、徽章等);含 `video_thumb_html(url)`:把 YouTube/B站视频链接渲染成可点击略缩图(YouTube 直接拼 `img.youtube.com`,B站调 API 取封面再经 weserv 代理绕过防盗链,取不到时返回空串降级为纯链接)
  - `anniversaries.py` / `media_spectrum.py` / `news_fetcher.py` — 对应页面的业务逻辑
- `scripts/` — 数据写入脚本,**不被网页调用**,由本机 Claude 定时任务和 cron 触发:
  - `playbook_to_db.py` — Politico 邮件抽取结果入库(幂等,自动去重)
  - `screenshot_to_db.py` — 行程截图解析结果入库(幂等)。**入口是 launchd 任务**(见下「截图入库 launchd」),不在 `scheduled-tasks/`
  - `photo_to_gallery.py` — 照片入图库
  - 其余:抓新闻、备份、纪念日通知等
- `scheduled-tasks/` — 本机 Claude Code 定时任务的**权威副本**(指令 + 解析逻辑),纳入版本控制做备份。harness 实际从 `~/.claude/scheduled-tasks/<任务名>/` 读取,那边的文件是**软链接指回本目录**,所以改这里两边同步:
  - `paris-playbook-daily/` — 每天 07:07 读 Politico Paris Playbook 邮件→抽 Attal/Séjourné 行程+新闻→走 `scripts/playbook_to_db.py` 入库
    - `SKILL.md` — agent 指令
    - `extract_playbook.py` — 邮件正文提取器。**默认精简模式**只输出两人为主语的行程句(标注 `[当天]`/`[周六]`/`[周日]` + 合并带时间的延续句)和提到两人的正文段,输出 ~3KB;`--full` 兜底打印完整 AGENDA+正文。精简是刻意的:旧版把 35KB+ 原文丢给 agent,曾让某天运行在插入前烧光预算、整天没入库

### 截图入库 launchd(`attal-screenshot-watch`,**不在 scheduled-tasks/**)

「iCloud『Attal行程截图』文件夹 → 解析入 `schedule`/`images`」走 **launchd**(不是 app 内置定时任务,因为后者 Mac 睡眠会错过且不补跑)。这套住在 `~/.claude/local-automation/attal-screenshot-watch/`:`run.sh`(launchd 包装器:查文件夹有没有图→有才 headless 跑 claude)+ `.env`(`CLAUDE_CODE_OAUTH_TOKEN`,headless 不继承桌面 app 登录态)+ `run.log`;plist 在 `~/Library/LaunchAgents/com.sa-archive.screenshot-watch.plist`(每天 8/12/16/20:15)。解析指令 `~/.claude/scheduled-tasks/attal-screenshot-watch/SKILL.md`(分类→`scripts/screenshot_to_db.py`/`photo_to_gallery.py`→删文件)。

- **必须的 macOS 权限坑(踩过):监控文件夹在 iCloud Drive(`~/Library/Mobile Documents`)是 TCC 保护区,launchd 拉起的 `/bin/bash` 默认没『完全磁盘访问』权限,`ls` 该目录直接 `Operation not permitted`。** 表现极隐蔽:`run.sh` 的 `nullglob` 把「没权限看见」误当成「无图」静默跳过,日志只刷「无图」、永不报错——曾连烂 26 次、一个多月没人发现「今天存的截图没入库」。交互式 Terminal 能看到是因为 Terminal 有 FDA,误导排查。
  - **修法:系统设置→隐私与安全性→完全磁盘访问,加入 `/bin/bash`(文件选择器按 ⌘⇧G 输 `/bin/bash`)和 `Claude.app`**。这步只能手动点,TCC 不能用命令授予
  - `run.sh` 已加固:开头显式 `ls "$WATCH"` 探一次,访问不了就大声报错 + `exit 1`,不再伪装成「无图」
- 手动补跑/验证:`launchctl kickstart -k gui/$(id -u)/com.sa-archive.screenshot-watch`,看 `run.log`。**应急绕过 launchd**:可在有 FDA 的交互式会话里直接 Read 图→拼 `{"schedule":[...]}` JSON→`python3 scripts/screenshot_to_db.py` 入库→删图(2026-06-21 就是这么把积压的两条救回来的)

### Telegram 截图机器人(`telegram-bot/` + `telegram_ingest.yml`,2026-10-28 加)

- 用户换了三星手机,iCloud 文件夹那条截图管道用不上了。现在 **GA 和 SS 的行程截图/文字都发给同一个 Telegram 机器人** → Cloudflare Worker(`telegram-bot/worker.js`,校验 webhook secret + `ALLOWED_USER_IDS` 白名单)→ `repository_dispatch`(type `telegram`)→ `telegram_ingest.yml` → `run_ci.sh`:`tg.py fetch` 下载图片 → headless claude 按 `telegram-bot/SKILL_ci.md` 解析 → `scripts/screenshot_to_db.py` 入 `schedule`(纯照片走 `photo_to_gallery.py`)→ `tg.py reply` 回复入库结果。**失败也会回「⚠️ 处理失败」+ run 链接,不静默**
- **截图本身也存**:`tg.py fetch` 先把图传到 Supabase Storage `gallery` bucket(`schedule/` 前缀,公开链接),写进 `description` 末尾的 `| 图: <url>`(schedule 表没有图片字段);行程日历卡片据此显示缩略图(`_desc_image`),「⬆️ 收入大事记」和 `sync_schedule_to_events.py` 都会把它带进 `events.image_url`。没别的链接时 `source_url` 也填这张图
- 入库条目 `description` 以 `[TELEGRAM]` 开头,行程日历出「📱 截图」徽章;ssga-news-monitor Agenda、`sync_schedule_to_events` 照常读(都不过滤这个标签)。**只是额外入口**,新闻抽取/ICS/Playbook 都照跑
- **一个入口收所有东西(2026-10-29)**:`SKILL_ci.md` 按内容把消息分到 行程(`schedule`)/ 新闻(`news`,`telegram-bot/save.py news`,id=md5(url) upsert)/ 大事记(`events`,`save.py event`,中文标题、按 日期+人+标题 去重、记审计 `admin_name="Telegram 机器人"`)/ 图库;说明里写「行程/新闻/大事记/图库」可强制
- **主动推送(2026-10-29)**:`telegram_alerts.yml`(本仓库任一 workflow 失败就推;ssga-news-monitor、sejourn-calendar 各有一份,新增 workflow 要把 name 加进监听列表)、`telegram_push.yml`(每 30 分钟,`push.py`:自己抓 + 读 `news` 表 48h 内新行(ssga 写进来的),新闻按 id 和标题双 key 去重;标题经 Google 翻译免费接口(`translate.googleapis.com`,`client=gtx`,无 key、不占 Claude 额度)译成中文,中文在上、原文链接在下,翻译失败只显示原文;新闻 SS/GA/S&A 全推(GA 原本只推行程预告/大媒体专访,用户要求改全推);新行程;新照片——读 photo-monitor 写的 Supabase `photo_alerts` 表(Getty/Alamy/Imago/Flickr/欧盟影像库/欧洲议会/Reuters/Shutterstock,SS+GA),单独发一条并开第一张的链接预览,photo-monitor 自己的 ntfy 照旧(用户要求保留);新来源第一次运行静默记已推(`SILENT_FIRST_RUN`);去重记 `profile_items` section `tg_push_seen`)、`telegram_daily.yml`(cron-job.org 每天伦敦 20:13 触发,workflow 里不设 GH schedule 以免一天两份;`daily.py` 收素材 → claude 按 `SKILL_daily.md` 写中文汇总;claude 失败就发原始素材并标红)。都需要 Actions secret `TELEGRAM_CHAT_ID`。`collect_news(include_official=False)` 是给推送用的(不爬 attalpresident.fr 全站)
- **2026-10-29 部署踩坑**:第一个机器人 @SA_archive_assistant_bot 在 `/revoke` 换 token 后,Telegram 对它的所有请求(连 `getMe`)都返回 504 Gateway Timeout,新建的机器人一切正常 → 换用新机器人。排查顺序:先用 token 直接开 `getMe`,只有这个机器人慢就换机器人。`telegram_setup.yml` / Worker 的 `/setup`、`/status` 是为这次排查加的
- **星期几不让模型自己算(2026-12-22)**:截图只写「MARDI 18h」,模型把 12-23(周三)当周二入了库;`tg.py fetch` 现在在 message.json 里附 `weekdays` 日期↔星期对照表,`SKILL_ci.md` 要求查表
- **撤回(2026-11-07)**:回复某条消息(或机器人的结果回复)发「撤回」/「撤回 行程|新闻|大事记|图库」,或直接发「撤回」撤最近一条 → `undo.py` 按清单删除(不跑 claude)。清单来自各入库脚本在 `$TG_LEDGER` 设置时记下的新行 id,`run_ci.sh` 结束时存进 `profile_items`(section `tg_ledger`)。行程连带删 `sync_schedule_to_events` 同步出的大事记;上线前的截图消息靠图片名 `_<chat>_<消息id>.` 找回,纯文字旧消息撤不了。新增写库点要记得调 `_ledger()`,否则撤回不到
- **照片机器人(2026-12 加,第二个机器人)**:只收照片,给手机网页相册攒图(原为微信小程序)。同一份 `worker.js` 再部署一个 Worker(变量 `DISPATCH_EVENT=telegram_photo`)→ `telegram_photo.yml` → `telegram-bot/photo.py`(**不经 claude**,说明按规则解析人物/来源/日期)→ Storage `gallery/miniapp/` + `images`(`miniapp=true`、`credit` 来源署名、`tg_msg`/`tg_group` 供撤回/修改/相册认领说明)。新列见 `scripts/sql/2026-12_images_miniapp.sql`(没跑之前图库页添加图片会自动去掉这两列照常写)。图库页管理员可逐张切换「📱 放进网页相册」,**`私下照片` 分类永不进网页相册**。secret `TELEGRAM_PHOTO_BOT_TOKEN`。每次处理成功后 `pwa_deploy.yml` 经 `workflow_run` 自动重新部署,连发由 concurrency 合并。**也收视频**(≤20MB,ffmpeg 压 720p,`drive_url`=封面、`video_url`=mp4,列见 `scripts/sql/2026-12_images_video.sql`);Storage 用到 `LIMIT_MB`(1000)的 90% 拒收视频。说明里 `#标签` 可写几个(`images.album` 一列、空格隔开,规则在 `telegram-bot/photo_tags.py`,`pwa/site/admin.js` 的 `cleanTags` 同步;`#SS`/`#GA` 归人物不算标签)。**每日简报**:`telegram_daily.yml` 发完汇总后 `digest.py submit` 存 `daily_digest` **直接 `published`,不用先审**(2026-12-22 用户确认);有错由最终管理员事后在 `app_pages/15_📝_每日简报.py` 勾行删除/改文字/撤下,或回复照片机器人那条消息(`photo.py`);网页只导出 `status=published`。~~国名换国旗 emoji~~ **2026-12 用户改主意:国名一律用正常文字**,`sensitive.flagify` 不再调用(函数保留)。用法见 `telegram-bot/README.md`「照片机器人」
- **手机网页 PWA「S&A 档案馆」(2026-12 加,取代微信小程序方案;原名「S&A 时光簿」是为小程序起的,用户要求改回档案馆、Pages 项目 `sa-archive`)**:小程序备案要求说明「S&A 是谁、与本人关系」,用户放弃;改做 PWA。`pwa/build_data.py` 导出可公开数据(行程过去 60 天~未来 60 天、机翻、跳过推测条目;相册=images `miniapp=true` 非私下照片,`data.json` 的 `photos`,网页按 全部/SS/GA + 自由标签筛选(用户要求,取代原来的合集页);大事记默认 S&A/两人,可切换看 SS/GA 单人的(2026-12-22 用户要求;`data.json` 的 `solo`,不含 `source="行程同步"` 的日常行程;首页海报/那年今日/月历/访客提醒仍只用两人的 `moments`),连同「相关内容」链接(`event_links`,PDF 附件不公开);每日简报最近 14 天)→ `pwa/site/data.json` → `pwa_deploy.yml` 部署 Cloudflare Pages(`sa-archive.pages.dev`,secrets `CLOUDFLARE_API_TOKEN`/`CLOUDFLARE_ACCOUNT_ID`)。`miniapp` 列名沿用,含义=进网页相册。**网页不受小程序审核约束(用户明确要求解除):涉华内容照常上,每日简报自动发布**;国名用正常文字,不换国旗(用户 2026-12 改)。部署步骤见 `pwa/README.md`
- **PWA 行程月历(2026-12-22 加)**:「行程」默认月历视图(`app.js` 的 `calendar()`),右上可切回列表;蓝点 SS、金点 GA,有两人大事记的日子整格浅红。可翻月份 = `data.json` 行程的首尾日期,早于第一条的日子显示灰色;过去留多久由 `build_data.PAST_DAYS` 定(改了要同步列表里的「最近 60 天」标题)
- **人工译文(2026-12-22 加)**:`pwa/translations_manual.json`(原文 → 中文)优先于 Google 机翻;要纠正某条机翻或接口限流时补译文,往里加一行即可。GitHub 机器常被 Google 免费接口限流,所以 `build_data` 先翻近 14 天行程和新闻、旧行程最后翻
- **PWA 配色(2026-12-22 用户选定)**:浅蓝底;**粉色(`--sa`/`--sa-bg`)只给两人的内容**,链接、按钮、选中用蓝色 `--accent`;SS 蓝、GA 金;**全站只用黑体**(标题原是宋体,安卓多半没有、两种手机不一致,用户选定统一)。旗帜原色、背景图都试过,用户觉得丑。加样式用 `style.css` 顶部的变量,别写死颜色
- **PWA 新访客交互指引(2026-12-23 加)**:`pwa/site/tour.js`,第一次打开自动来一次、亮出真实按钮让访客跟着点(用户要交互的,不要卡片),可跳过,`#me` 页可重看;老访客不弹。改标签页/月历配色/安装步骤时要同步改里面的选择器和文字
- **PWA 自动换新版**:`data.json` 带 `app_ver`(site 下 html/js/css 的指纹),切回前台时发现变了就自动重新加载;另有**下拉更新**(只在桌面图标打开时启用,iPhone 桌面版没有自带的;用户选下拉不要按钮)
- **PWA 新闻 tab(2026-12-22 加)**:底部「我的」换成「新闻」,原内容收进右上角圆章(`#me`)。`build_data.news()` 读 `news` 表(GA 7 天、两人 30 天、SS 标题点名的 30 天/只在正文提到的 7 天),同一事件按标题词合并成 `others`;首页简报后放 3 条,两人的置顶。**和 Telegram 同步**:`push.py` 每 30 分钟把抓到的新条目也写进 `news`(`save_news`),随后 `pwa_deploy.yml` 重新部署;attalpresident.fr 官网文章两边都要等 `fetch_news.yml`(约每 4 小时:`telegram_push.yml` 最后一步检查,离上次满 4 小时就触发,抓完接着部署网页;GH 自带定时只作兜底)。两人同框的 ntfy 由先入库的一方发(`news_fetcher.ntfy_sa`)。**删新闻**(网页 🗑️ / Streamlit)会在 `profile_items` section `news_deleted` 记 id+标题,自动写 `news` 的地方都要过 `utils/news_deleted.blocked()`,否则又抓回来;ssga 写回来的由 `push.py` 清掉;管理员经 Telegram / Streamlit 重新添加会自动解除(`add_news.yml` 不会)。图标是天蓝底 S♥A 圆章(用户 2026-12-22 选定,取代欧盟蓝金),`pwa/build_icons.py` 生成(Montserrat Bold;A 特意往爱心靠,两边看起来才一样宽)
- **访客提醒(Web Push,2026-12-22 加)**:网页「提醒与关于」页(右上角圆章)开关 → `pwa/functions/api/push.js`(Cloudflare Pages Function)→ Supabase `push_subs`;`pwa/visitor_push.py` 在每次部署后按 `data.json` 发(同框新条目/标题带时间的行程开始前 45 分钟内/每日简报),去重表 `push_sent`,签名密钥 `push_config`(自动生成,**不可加进 backup_tables**)。建表 `scripts/sql/2026-12_push.sql`。`pwa_deploy.yml` 靠 `workflow_run` 跟在 Telegram realtime push 后面每 30 分钟跑
- **手机网页管理员登录(2026-12-22 加)**:「提醒与关于」页(右上角圆章 `#me`)底部,单一密码(secret `PWA_ADMIN_PASSWORD` → Pages 变量 `ADMIN_PASSWORD`,至少 12 位,只有用户本人有)→ `pwa/functions/api/admin.js` + `pwa/site/admin.js`,改/删行程、改/撤简报。**行程修正的指纹算法和 `utils/schedule_overrides.py` 是两份实现,改一处要同步另一处**。只提交改动过的字段(网页显示的是机翻,别覆盖原文);改动先存本机 `patches` 立即生效,等 `data.json` 更新后自动作废。**五个标签页都能编辑**(用户要求,各页能做什么见 `pwa/README.md`):改新闻标题/人物记在 `profile_items` section `news_override`(`utils/news_overrides.py`,因为 `fetch_news` 会按 id 覆盖 `news` 表);大事记类型清单 `EVENT_TAGS`(`pwa/site/admin.js`)要和 `EVENT_TAG_OPTIONS` 同步;`admin.js` 的 `toMoment` 和 `build_data.py` 各写一份,改口径两边同步
- **`repository_dispatch` 只触发默认分支上的 workflow**,改了 workflow 要合并到 main 才生效
- 每条消息一个 run,**刻意不设 `concurrency`**(GH 只保留一个排队 run,连发会取消中间的)
- 部署步骤和排查见 `telegram-bot/README.md`。凭证:Worker 里 `TELEGRAM_BOT_TOKEN`/`TELEGRAM_WEBHOOK_SECRET`/`GITHUB_TOKEN`(fine-grained,Contents RW,会过期)/`GITHUB_REPO`/`ALLOWED_USER_IDS`;Actions secret 新增 `TELEGRAM_BOT_TOKEN`,其余与 Playbook 共用

### Paris Playbook 入库(**2026-08-06 起 = GitHub Actions CI `playbook_ingest.yml`**,原 launchd 已退役)

每日抓 Politico Paris Playbook 邮件→抽 Attal/Séjourné 行程+新闻→入 `schedule`/`news`。演进史:app 内置任务(`paris-playbook-daily`,睡眠漏跑)→ launchd(`com.sa-archive.paris-playbook`,2026-06-24)→ **GitHub Actions CI(2026-08-06)**。搬到 CI 的原因同截图任务:launchd 靠本机,Mac 睡眠时定时落空(2026-08-04~06 连续断供、Agenda 连日空)。**生产路径现以 CI 为准;下面的 launchd 细节保留作历史 + 本地应急兜底。**

> **CI 版(`.github/workflows/playbook_ingest.yml` + `run_ci.sh` + `SKILL_ci.md`)**
> - 流程同三段(IMAP 抓信 → `extract_playbook.py` 抽文本 → headless `claude -p` 构 JSON 入库),但路径用仓库相对、凭据走 **Actions secrets**、超时用 GNU `timeout`、`run_ci.sh` 取代 `run.sh`。
> - **触发:** 主力 cron-job.org 打 `workflow_dispatch`(05:30/15:30 UTC),GH 自带 `schedule`(05:20/15:20 UTC)仅松散兜底。**GH schedule 尽力而为(可能延迟/漏跑),不能当唯一触发。**
> - **三把凭证都会过期,任一失效整条断供。排查「`schedule` 表连日无新行程」按此逐一验证:**
>   1. `GMAIL_APP_PASSWORD` — IMAP 读 Playbook 邮件。失效报 `[AUTHENTICATIONFAILED] Invalid credentials`。**被登出(会话过期)不会撤销 app password;只有改 Google 密码 / 关两步验证 / 手动撤销 / 账号安全重置才会。** 去 myaccount.google.com/apppasswords 重生成 16 位。
>   2. `CLAUDE_CODE_OAUTH_TOKEN` — headless claude 解析入库。失效报 `401 OAuth access token has been revoked`(约一年过期或订阅变动被撤)。本机 `claude setup-token` 重生成。**粘进 GH secret 必须单行无换行**,否则报 `Invalid Authorization header value ... contains a line break`。
>   3. `SUPABASE_URL` / `SUPABASE_KEY` / `SUPABASE_SERVICE_KEY` — 写 `schedule`/`news` 表。
> - **手动补抓:** Actions → "Paris Playbook ingest" → Run workflow,`since_days` 调大即回溯。幂等,重跑不重复写。
> - **2026-08-28 大修:** ① workflow 于 8/6 新增后 GH schedule 一直没注册触发,**22 天零自动运行**、`schedule` 表断供、ssga Agenda 连日空 —— 靠一次 push 重新注册定时(仍需 cron-job.org 补主力);② 三把凭证里 Gmail 密码 + OAuth token 同时失效,逐一轮换后跑通(入库 7 条行程 / 6 条新闻)。**注:Politico 8 月中旬休刊约两周,那段本就无邮件、正常跳过,非故障。**

- 住在 `~/.claude/local-automation/paris-playbook-daily/`:`run.sh` + `.env` + `run.log`;plist 在 `~/Library/LaunchAgents/com.sa-archive.paris-playbook.plist`(每天 **06:30** 抓当天刊 + 12:15 补抓近 2 天,覆盖周末漏跑/早上没醒)。**06:30 是 2026-06-27 从 07:15 提前的**:Playbook 邮件约 6 点到,而下游 ssga-news-monitor 的早班简报 ~07:50(BST)就发出,Agenda 要赶在那之前入库,所以留半小时 + 重试缓冲。改了 plist 后必须 `launchctl unload && load` 重载才生效
- **和截图任务的关键区别:本任务要读 Gmail,而 headless `claude -p` 不继承桌面 app 的 Gmail 连接器(CLI 里没有任何 MCP server)。** 所以流程是三段:① `scripts/fetch_playbook_email.py` 用 **IMAP** 直连 Gmail 抓信→JSON;② `scheduled-tasks/paris-playbook-daily/extract_playbook.py` 抽成干净文本;③ headless claude 按 `SKILL_launchd.md` 读文本构 JSON→`scripts/playbook_to_db.py` 入库(幂等)
- **鉴权两把:** `.env` 里 `CLAUDE_CODE_OAUTH_TOKEN`(headless claude,复用截图任务那把)+ `GMAIL_USER`/`GMAIL_APP_PASSWORD`(**Gmail 应用专用密码**,需先开两步验证,去 myaccount.google.com/apppasswords 生成 16 位**全小写**;Gmail 普通密码无法 IMAP 登录,普通密码/含大写或≠16 位会被 `[AUTHENTICATIONFAILED] Invalid credentials` 拒)。同一把密码 IMAP 收信 + SMTP 发告警共用。`.env` chmod 600、不进 git
- `run.sh` 已加固:所有失败分支统一走 `fail()` —— **大声报错 + exit 1,且 SMTP 发一封告警邮件到自己邮箱**(`scripts/send_alert.py`,标题「⚠️ Paris Playbook 入库报错」,正文带最近 25 行 run.log)。覆盖:缺 token/密码、IMAP 抓信失败、抽取失败、找不到 claude、入库步骤异常退出。**「无新邮件」是正常情况,正常 exit 0、不告警**。不静默跳过(吸取截图任务那次「静默漏 26 回」的教训)
  - **headless claude 那步(Step 3)做了重试**:claude CLI 调 Anthropic API 偶发瞬时网络错(`socket connection closed` / `ECONNRESET`),一跑就 exit 1 会误发告警。现在最多跑 3 次、失败间隔递增(10s/20s),全失败才走 `fail()`。入库脚本幂等(指纹去重),重试不会重复写库。2026-06-25 起加,此前 12:15 补抓那跑常因这类瞬时错误误报告警(07:15 当天数据其实已入库)
  - **`$CLAUDE` 路径每次重试重新解析,不缓存(2026-06-27 修)**:`run.sh` 用 `ls -dt .../claude-code/*/.../claude | head -1` 找最新版二进制。原来只在循环外解析一次,**若 Claude.app 在两次重试之间自动升级(版本目录名变,如 2.1.177→2.1.187),缓存的旧路径就失效,后续重试全 `exit 127`(No such file or directory)而非真正重试**——2026-06-26 早班就这么连挂 3 次误报告警。现在路径解析挪进重试循环内,每次重新找最新版
  - 告警是同源凭据局限:若 Gmail 密码失效,IMAP 与 SMTP 都用同一把 → 收不到告警邮件,但 `run.log` 会记 `send_alert: 发信失败`。要彻底兜底需加 macOS 桌面通知做第二通道(暂未加)
- repo 里只纳管逻辑(`SKILL_launchd.md`、`extract_playbook.py`、`scripts/fetch_playbook_email.py`、`scripts/send_alert.py`),infra(run.sh/.env/plist)只在 `~/.claude`,与截图任务一致
- 手动补跑/验证:`launchctl kickstart -k gui/$(id -u)/com.sa-archive.paris-playbook`,看 `run.log`。**应急手动补跑**:在有 Gmail 连接器的交互式会话里仍可走旧 `SKILL.md`(Gmail MCP 版,保留作兜底)

### 手动加行程 / 新闻(GitHub Actions)

- **`add_schedule.yml`**(Actions → "Add schedule entry (manual)",2026-10-21 加):填 人物/日期/标题/地点/链接/备注,`scripts/add_schedule.py` 用仓库 secret `SUPABASE_SERVICE_KEY` 写进 `schedule`(`description` 带 `[MANUAL]`),行程日历和 ssga-news-monitor 邮件 Agenda 都会读到。按 人+日期+链接/标题 幂等。用于新闻里有、自动抽取没收到的行程。**放在本仓库是因为只有这里配了 `SUPABASE_SERVICE_KEY`**(ssga-news-monitor 没配)
- `add_news.yml`:同理手动补一条新闻进 `news`
- **`delete_schedule.yml`**(Actions → "Delete schedule entry (manual)",2026-11-04 加):按 人+日期+标题关键词 删一条错误行程(SS 的条目在行程日历里没有删除按钮)。默认 `dry_run` 只打印命中条目,确认后取消再跑;命中多条默认拒绝;顺带删掉 `sync_schedule_to_events` 已同步进大事记的同一条(`source="行程同步"`),都记 `audit_log`(`admin_name="手动删除(workflow)"`)

### 行程自动收入大事记(`sync_schedule_to_events.yml`,2026-10-23 加)

- 「💞 交汇时刻」页只读 `events`(大事记),**不读行程**;过去行程只能靠管理员在行程日历逐条点「⬆️ 收入大事记」,没人点就断更(6 月后断了 4 个月)
- 现每天 22:41 UTC 由 `scripts/sync_schedule_to_events.py` 把**已发生**的行程(SS:ICS + `schedule`;GA/S&A:`schedule`,跳过 `[AN_AUTO]`/`[EU_AUTO]`/`[EP_MAYBE]`/`[COUNCIL_AUTO]` 推测条目)写进 `events`,标签 `🗓️ 日常行程`、`source="行程同步"`,回看 14 天。同人同日相似标题合并(ICS 与 schedule、Playbook 重复条目);GA/S&A 另按「同一家媒体」或「同一地名」合并(Playbook+官网+IG 同一件事三种措辞),优先留带链接的;「Sont notamment…」「J-30」这类 Playbook 名单/预告句丢弃
- 标题只做轻量中文化(`meets/receives X`→`与X 会晤`、`visits`→`参观`、`participates in`→`参加`),其余保留原文,**管理员事后手改**
- **幂等靠指纹**:每条同步过的行程在 `profile_items`(person=`S&A`, section=`schedule_sync`)记一行 `key=md5(人|日期|原标题)`,所以改标题、删条目都不会被重新加回。审计日志 `admin_name="行程同步(自动)"`
- 手动补录/预览:Actions → "Sync schedule → 大事记",`since` 填起始日,`dry_run` 只打印

## 数据库(Supabase)

主要表:`news`(新闻)、`schedule`(行程)、`events`(大事记)、`images`(图库)、`files`(上传文件)、`audit_log`(操作日志)。
凭据在 `.streamlit/secrets.toml`(不进 git);页面端经 `utils/database.py` 访问,scripts/ 自己读同一个 secrets 文件。

## 大事记页面(`pages/1_📅_大事记.py`)约定

- 一条大事记自带 `tag`(类型标签),并可挂多条 `event_links`(相关内容:新闻、IG、推文、视频等),后者存在 `event_links` 表,启用了 RLS,**必须用 service key(`get_supabase_admin`)才能读写**
- 视频略缩图:`source_url` 本身是视频、或 `event_links` 里的链接是视频时,自动调 `video_thumb_html` 出可点击略缩图(卡片正文 + 相关内容两处)
- 类型标签是**两级**结构:Bilibili 不是顶层类型,而是「🎙️ 采访」的平台子集(B站永远不是第一手源,但常托管采访)。存库格式 `🎙️ 采访 · 📺 Bilibili`,用 `split_event_tag` / `join_event_tag` 拆拼。事件表单顶层选项用 `EVENT_TAG_OPTIONS`(不含 Bilibili)+ 并排的 `PLATFORM_OPTIONS`;**筛选和配色都按主类型归并**(选「采访」能筛到带平台的条目),并兼容旧的独立 `📺 Bilibili` 数据(展示照旧,编辑时自动转成新格式)
- 标签清单定义在 `TAG_OPTIONS` / `TAG_OPTIONS_EN`(中英一一对应)和 `TAG_COLOR`(徽章配色)三处,加新标签要同步改这三处;`EVENT_TAG_OPTIONS` 由 `TAG_OPTIONS` 自动派生(只剔除 Bilibili),所以新标签会自动出现在添加·编辑表单和类型筛选里。行程/事件类标签:`🗓️ 日常行程`(行程日历同步默认)、`⭐ 重要行程/事件`、`📣 重大宣布`(职位升迁、重大事件等)
- 注意 `event_links` 的类型选择器仍用完整 `TAG_OPTIONS`(保留顶层 Bilibili —— 那里作为「平台」是合理的),别和事件类型混为一谈
- `st.form` 内控件不能联动(选完才提交),所以「采访平台」下拉始终显示、提示「仅采访时生效」,选别的类型时平台值会被忽略
- 图片存 `image_url`(可多张,换行/逗号分隔,`parse_image_urls` 拆、`render_images` 显示)。两种来源并存:**① 直传 Cloudinary**(添加/编辑表单的图片 `file_uploader` → `upload_to_cloudinary` → 公开 URL,凭据走 secrets.toml 的 `[cloudinary]`,所有管理员共享、不依赖私人网盘,免费额度远大于 Supabase Storage);**② 图片外链文本框**(兜底,贴已有 gdrive/IG 链接)。上传的 URL 自动追加到外链之后合并存入 `image_url`,老的 gdrive 链接经 `gdrive_to_img_url` 照常显示。**线上 Cloudinary 凭据要在 Streamlit Cloud 的 Secrets 单独填一份才生效**

### Excel 批量导入(页面底部「📥 从 Excel 批量导入大事记」)

- **预览式**:上传 → 自动解析出可编辑表 → 管理员核对/直接改/删行 → 点「✅ 确认导入」才写库。不再像旧版那样传完盲猜对不对
- **用 pandas 读第一个工作表**(`pd.read_excel(..., sheet_name=0)`,不管工作表叫什么,比旧版手写 zipfile+XML 稳),`requirements.txt` 已有 `pandas`/`openpyxl`。**只收 `.xlsx`**(openpyxl 不认 `.xls`)
- **按表头名认列,不认列的位置**:扫描每行找表头,`HEADER_ALIASES` 把单元格(中英别名:年份/Year、日期/Date、人物/Person、标题/事件/Title、来源/Source、备注/Note)映射到字段;**至少认出「人物」+「标题」才算表头**。认不出列名时**回退到旧的位置式** `A=年份 B=日期 C=人物 D=标题 E=来源 F=备注`(且兼容 A 列写 `Year` 的老表),所以历史表照样能传
- 人物列经 `person_map` 归一(大小写不敏感):`ss`→Stéphane Séjourné、`ga`→Gabriel Attal、`两人`/`ss&ga`→两人、`s&a`/`sa`→S&A。日期 `_to_date`:真日期格直接取 ISO、纯数字按 Excel 序列号(`1899-12-30` 基准)换算、其它原样,空则回退年份列
- **幂等去重**:`(date, person, title)` 指纹,跳过库里已存在的 + 同份表内部重复,所以**整张更新后的表可重复上传,只补新增**
- **失败必报错并记审计**:读不开文件、找不到表头、识别 0 条,都弹红字说明原因并写一条 `log_audit("import_fail", "events", None, ...)`;**绝不再静默弹「成功导入 0 条」**(旧版那样让人以为成功、查不出错,曾让管理员连试 5 次)

### 批量删除(页面底部「🗑️ 批量删除大事记」,仅 `is_admin` 可见)

- 危险操作,做成 **筛选 → 勾选 → 二次确认** 三步:按人物/标题关键词筛选缩小范围 → `st.data_editor` 里勾选要删的行(只「删除?」勾选列可动,其余只读防误改) → **必须勾「我确认删除选中的 N 条」复选框,删除按钮才解锁**;选中 ≥20 条额外弹黄字警告
- 逐条走 `delete_event(id)`(已自动记 `delete` 审计),带进度条。**故意不做「全选」**,不让一键清空太顺手
- 删事件不连带删 `event_links`(和单条删除行为一致)。**在线无法撤销**,误删只能靠每周 GitHub Actions 的 JSON 备份(`scripts/backup_tables.py`,留 90 天)恢复——面板顶部已写这条提示

## 操作日志(审计)

- 所有管理员写库操作都要落到 `audit_log` 表:`log_audit(action, table_name, record_id, detail)`,`action` 用 `insert`/`update`/`delete`。操作人(`admin_name`/`admin_role`)从会话取(登录时由 `admin_sidebar` 写入)
- `log_audit` **永不抛异常**,日志写失败也不能拖垮正常增删改;新增写库点时记得补一次调用
- `events` 的增删改已在 `database.py` 里自动记日志,**别在页面里重复记**;其它表(`schedule`/`event_links`/`images` 等)的写操作目前在各页面手动调 `log_audit`
- `action` 除了 `insert`/`update`/`delete`,大事记 Excel 导入失败时还会写 `import_fail`(读不开文件/找不到表头/识别 0 条),`detail` 里有原因——排查「某管理员导入没成功」时直接查这个
- 「🧾 操作记录」页(`pages/13_🧾_操作记录.py`)展示最近记录,**仅最终管理员(`is_super_admin`)可见**,页内用 `st.stop()` 拦住非最终管理员

## 新闻页(`pages/3_📰_新闻.py`)约定

- 筛选栏支持:人物、**按日期检索**(`day_filter`,留空=不限,选中只看当天发布)、显示条数、标题关键词。日期检索经 `get_news(day=...)` 实现,按 `published_at` 当天 `[当天 00:00, 次日 00:00)` 范围过滤(兼容带时间戳存储);筛选条件(含日期)都并入分页重置 key,变更自动回第 1 页
- `get_news` 的 `keyword` 用 `or_(title.ilike,source.ilike)` 同时匹配**标题或来源**(不搜摘要)。专访常拿引言当标题、不含媒体/人名,只搜标题会漏,搜来源(如 `society`/`parismatch`)才定位得到
- **引言式标题挂来源**:新闻列表渲染时,若标题**既不含人名(attal/séjourné)也不含刊名**,自动在标题前挂来源(显示成 `Society：「Je ne fais pas…」`),否则一眼认不出是谁的专访。只改显示、不动库里存的原始 `title`,对已入库数据立即生效
- **`when:2d` 近期搜索(2026-10-29 加)**:`MEDIA_FEEDS` 最前面是 `_GN_RECENT_FEEDS`(搜索词照搬 ssga-news-monitor 的 `SEJOURNE_*_QUERIES`/`ATTAL_EN_QUERIES`)。Google News 按相关度排、只给前 ~100 条,不加 `when:2d` 时人名搜索前排全是旧稿——当天 SS 在加拿大出访,档案馆 24 小时内 SS 新闻竟是 0 条
- **ssga-news-monitor 也往 `news` 表写**(2026-10-29 加):邮件简报每班把 Sonnet 筛过的 SS / 两人同框文章(含只有 Google 快讯搜得到的)写进来,`summary` 是英文一句话摘要,`id`=md5(真实链接)。Google 快讯的 RSS 带用户私人参数,本仓库公开,所以不直接搬快讯链接,而是走这条路
- **新闻来源 = `utils/news_fetcher.py` 的 `MEDIA_FEEDS`(写死的 RSS 列表)+ Google News 按人名搜索(法语三条;Séjourné 另有英/意/德/西/波五个语言版(波兰语 2026-10-23 加,华沙之行只有波兰媒体预告) + `site:ansa.it` 定向,2026-10-21 加——澳大利亚之行只有意大利 ANSA 报了)+ attalpresident.fr**。网页/定时任务都走 `collect_news()`,**没在源列表里的媒体抓不到**——「某篇没进来」先查它的 RSS 在不在 `MEDIA_FEEDS`
- **覆盖单人专访,不只两人合体**:`_detect_person` 单独出现 "attal" 就判 `Gabriel Attal`、单独 "séjourné/sejourne" 判 `Stéphane Séjourné`、同现判 `S&A`;**标题或摘要不含任一人名的条目直接丢弃**。所以源里混进的无关报道会被过滤,放心加宽源
- 源除了主流报纸/电视/广播,还专门有一个**「杂志 / people」分区**(Society、Paris Match、VSD、Public、Closer、L'Obs People、Télérama、Les Inrocks、Vanity Fair、GQ 等)——人物专访、关系类内容多出在这里,靠人名过滤后入库
- **加新源前必须先实测 RSS 真能返回 entries**(法媒 RSS 地址换得勤、很多 `/feed`、`/rss.xml` 已失效返回空);死链别加进列表,白占位还拖慢抓取、污染日志。Society 当前可用地址是 `https://www.society-magazine.fr/feed/`
- `collect_news()` **顺序抓**约 40 个源,整跑约 60s;页面「抓取最新新闻」按钮会转约 1 分钟。要提速就改成并发(尚未做)

## 往期新闻页(`pages/10_📜_往期新闻.py`)约定

- 历史新闻统一以 `category='historical'` 存进同一张 `news` 表;页面只读 `category='historical'` 的记录,不和当期新闻混。两个导入入口都按人物+日期范围**按月**导入,`id` 取 url 的 md5、幂等可重跑补齐
- **首选:Google News 导入(`collect_historical_google`,主要出法语)**。与每日新闻同一套 Google 抓取,`hl=fr&gl=FR&ceid=FR:fr` + 日期算子 `after:`/`before:`(区间 `[after, before)`,按月查时 before 取下月 1 号覆盖整月)。**限流远比 GDELT 宽松**,每月上限约 100 条。来源优先取 `<source>` 发布商域名(`lemonde.fr`)、回退显示名;批量回填用 `_decode_gnews_url(..., resolve_http=False)` 只做快速 base64 解码(解不出就留 google 跳转链,点开仍可跳)。**这是解决「往期只有英语」的正解**——GDELT 的 `sourcecountry:FR` 按媒体注册国筛、会混进 connexionfrance/thelocal 这类法国本地英文媒体
- **备选:GDELT 导入**(免费全球新闻存档),保留作补充。**GDELT 用法的三条铁律**(踩过的坑,别再犯):
  - **限流极严:请求间隔必须 ≥5 秒**,违规直接 429。导入循环用闭包 `gdelt_get` 统一节流到 5.5s/请求;一旦被限流,惩罚会持续好几分钟。代价是跨多月导入耗时几分钟(有进度条)
  - **过滤算子要内联进 query**,写成 `query=...+sourcecountry:FR` / `sourcelang:english`;当成 `&sourcecountry=`/`&sourcelang=` URL 参数传会被 GDELT **静默无视**,拉回全球噪音而非法国媒体
  - 每月分两轮抓:① `sourcecountry:FR` 信任 GDELT 国别标签直收法媒,**不再按域名二次过滤**(否则误杀 connexionfrance.com/thelocal.fr 等 .com 法媒);② `sourcelang:english` 仅保留 `MAJOR_ENGLISH_DOMAINS` 白名单大媒体
- 429/失败次数会汇总后 `st.warning` 提示用户(别再像旧代码那样 `if not resp.ok: continue` 静默吞掉),失败时同范围重跑即可补齐
- 列表按 `_norm_title`(标题前 8 词排序)聚合多来源同一报道,主条目取来源质量最高的(.fr > 英语白名单 > 其它)

## 行程日历页(`pages/11_📆_行程日历.py`)约定

- 左栏 SS 行程来自 GitHub ICS 文件(实时解析,不入库),右栏 GA 行程来自 `schedule` 表;两者数据形状不同(SS 用 `date`,GA 用 `event_date`)
- **行程一键收入大事记**:管理员模式下,已发生(`past`/`ongoing`)的行程卡片右侧有「⬆️ 收入大事记」按钮(`st.columns` 加 `vertical_alignment="center"` 让按钮与多行卡片垂直居中),点开弹窗(`_import_to_timeline`)预填原文。行程原文多为法/英,**靠管理员手动译成中文再存**(刻意不接翻译 API),保存走 `add_event` 写入 `events`。类型标签默认 `🗓️ 日常行程`(`_IMPORT_TAG_OPTIONS` 列首即默认),可手动改成 `⭐ 重要行程/事件`、`📣 重大宣布` 等
- **编辑/删除行程(2026-12-22 加)**:卡片右侧 ✏️,**仅最终管理员(`is_super_admin`)**,用户明确要求只有自己能改(普通管理员连原来的 GA 删除按钮也没有了)。`schedule` 表的行直接改/删;ICS、影像库条目改不了源,记成修正。改过/删过的原条目都写进 `profile_items`(section `schedule_override`,逻辑在 `utils/schedule_overrides.py`),避免自动抽取重跑又写回来;本页、`pwa/build_data.py`、`sync_schedule_to_events.py`、`telegram-bot/daily.py` 读行程时都要 `apply` 一遍,新增读行程的地方也要。**ssga-news-monitor 自己读 ICS,看不到 ICS 条目的修正**
- 跳过预测条目(不显示收录按钮):`description` 含 `[AN_AUTO]`(GA 议会 QAG 规律推测)或 `[EU_AUTO]`(SS 委员会例会推测)的,都只是按周几规律推算、非确定行程
- 保存前按 `source_url` 查重并黄字提示(不强制拦截);两人同框时可在弹窗里把 person 改成 `S&A`
- **SS 影像库活动已写进 ICS(2026-10-12 起)**:`sejourn-calendar` 的 `sync.py` 每小时把欧盟影像库里他的 REPORTAGE/PHOTO/VIDEO 写进 `sejourn.ics`(DESCRIPTION 带 `[EU_AV]`、URL=影像库链接,同日同活动已有日历条目则不重复写),所以影像库活动现在**持久保留**、不再受 API 只返回最新 100 条的限制。`_parse_ics` 读 DESCRIPTION/URL 出 📷 徽章和 🔗;下面的实时 `[EU_AV]` 源按链接与 ICS 去重
- **SS 左栏也读 Supabase `schedule` 表**(`get_sejourne_db_schedule`,person=`Stéphane Séjourné`):Playbook 入库的 SS 行程 + ssga-news-monitor 从当天 SS 新闻里抽出的活动(`[NEWS_AUTO]`,徽章「📰 新闻」,Sonnet 自动抽取可能有误)。同日同标题与 ICS 去重
- **GA 右栏同理(2026-10-21 起)**:ssga-news-monitor 也从 GA 新闻里抽活动(电视辩论、出访、专访…),以 `[NEWS_AUTO]` 写入 `schedule`(person=`Gabriel Attal`),右栏 `get_attal_schedule` 直接读到,卡片出「📰 新闻」徽章
- **SS 左栏有两个补充源**,卡片靠 `description` 里的标记出徽章:
  - **`[EU_AV]` 欧盟影像库**:抓欧盟影像服务(audiovisual.ec.europa.eu)里提到 Séjourné 的照片/视频——常含官方日历(ICS)漏掉的会议。逻辑在 `utils/eu_av.py`(`fetch_sejourne_av`),直接查 EU AV 内部 Solr API、客户端按人名(`séjourn`/`sejourn`)过滤标题+摘要,**只读不入库**,页面端 `@st.cache_data(ttl=1800)` 缓存半小时、「🔄」刷新按钮一并清。**两处展示**:① 按日期对 ICS 去重后并进 `s_events` 行程列表(当天已有真实行程就跳过,避免重复),纯文字卡片标「📷 影像库」徽章;② 左栏底部「📷 欧盟影像库」折叠框展示**完整列表**(带缩略图,`_av_card`/`_av_row`),浏览用、不去重。两处管理员都能「⬆️ 收入大事记」(`source_url` 存原图链接,标题仍需手译)。API 细节(无关键词过滤、缩略图前缀拼法)见 `~/Documents/photo-monitor` 的 `sejourn_photo_monitor.py` 与其 CLAUDE.md——同一 API 的上游监控脚本
  - **`[EU_AUTO]` 委员会例会推测**:类比 GA 的 `[AN_AUTO]`,`predict_college_meetings` 为未来约 6 周推算欧盟委员会每周例会。**惯例:平时周三在布鲁塞尔;遇欧洲议会斯特拉斯堡全会周改周二在斯堡**——斯堡全会周(取周一)硬编码在 `_STRASBOURG_WEEK_MONDAYS_2026`(EP 官方 2026 会期表,**换年要更新这个集合**,缺数据则一律按周三),8 月夏休跳过,当天已有真实/影像库行程也跳过。徽章「🇪🇺 例会·推测」,不入库、不出收录按钮。**2026-10-12 起 sejourn-calendar 也把未来 6 周的例会(`[EU_AUTO]`,斯堡周从 EP 开放数据 API 读)写进 ICS 并推 ntfy**,本页按日期去重,自己的推测只补 ICS 没覆盖的日子。**惯例有例外**(影像库 2025-05~2026-10 共 51 次例会:周三 26、周二 20——斯堡周全对上——、零星周四/五;2026-10-27 非斯堡周却在布鲁塞尔周二开),所以 2026-10-27 起:sync.py 用**冯德莱恩日程**(聚合日历页里的例会条目,能提前看到)和**影像库例会照片**(事后)给每周定日期,覆盖惯例;本页**按周去重**——某周行程里已有 `[EU_AUTO]` 或例会标题的条目,整周不再自己推测(`_COLLEGE_RE`)。同时 ICS 里还有:**`[EP_AGENDA]`** 议会委员会议程点名他(确认)、**`[EP_MAYBE]`** 他分管的 ITRE/IMCO 开会(可能出席)、**`[COUNCIL_AUTO]`** 竞争力理事会(默认出席),分别出徽章「🏛️ 议会议程 / 🏛️ 议会·可能 / 🇪🇺 理事会·推测」;推测类(EU_AUTO/EP_MAYBE/COUNCIL_AUTO)不出收录按钮

## 出差地图页(`app_pages/14_✈️_出差地图.py`)约定

- **完整更新流程、统计口径、用户偏好见 skill `.claude/skills/sejourne-missions/SKILL.md`**;对日历用 `scripts/missions_calendar_check.py`
- 侧边栏名「塞若内行程汇总」,挂在「行程日历」下当子项:`st.Page(..., url_path="sejourne-missions")` + app.py 里按 `a[href$="/sejourne-missions"]` 缩进的 CSS(改 url_path 要同步改 CSS)
- **改了 `utils/` 里的模块(如 `i18n.py`)后,Streamlit Cloud 自动重部署常不重载已导入的模块**,表现为导航显示成原始 key(`nav_missions`)——去后台 Reboot app
- **手机网页也有这一页(2026-12-22 加)**:PWA「行程」顶部卡片 → `#missions`(用户要求不占底部 tab),代码 `pwa/site/missions.js`,与本页各写一份(SVG,不用 plotly),改口径/样式两边同步;数据和坐标同源,更新报销表合并到 main 后自动重新部署
- 数据 = 欧委会公布的 SS 出差报销表(他委员主页 Transparency → Missions,xlsx,每两个月更新、每份都是上任以来全量),经 `scripts/missions_to_json.py <xlsx>` 转成 **`data/sejourne_missions.json`**(进 git,不入 Supabase)。页面只读这个 JSON,地图用 plotly `Scattergeo`(无需地图 token)
- 脚本**幂等、按出发日期合并**:手写字段 `paris`/`other`(中文摘要)、`calp`(日历确认的巴黎日期)、`note`、`stops_fixed=true` 的路线修正,重跑都保留;只刷新费用等官方字段。新条目的 `other` 先放法语原文并标 `fr=true`,**中文摘要要手动补**
- 城市坐标和中文名在 `utils/missions.py` 的 `CITIES`;新报销表出现没见过的地名,脚本直接报错,先补坐标再跑
- 里程是按「布鲁塞尔 → 各站 → 布鲁塞尔」直线距离估算;`role`(只去巴黎/最后回巴黎/途经…)和 `km` 在 `load_missions()` 里现算,不存 JSON
- 报销表只有整趟起止日,不写哪天在哪;2026-04 起能从 sejourn-calendar 的透明度登记处会议推出具体巴黎日期(写进 `calp`)。日历里 "Mission:" 开头的事件就是同一份报销数据(70/70 一致,DTEND 按 ICS 惯例晚一天)

## 约定

- 界面文案是中文(部分法语原文保留);代码注释用中文
- 涉及两人合体的内容,person 字段用 `"S&A"`,这是档案里最重要的分类
- requirements.txt 锁定大版本上界,防止 Streamlit Cloud 重新部署时装到不兼容新版——加依赖时保持这个写法
- 改样式优先用 app.py 里已有的 CSS 变量(`--cb`/`--t1` 等),别在页面里写死颜色
