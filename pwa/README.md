# S&A 档案馆 · 手机网页(PWA)

原来想做的微信小程序改成了手机网页：不用实名、不用备案。用手机浏览器打开，点「添加到主屏幕」以后，就跟 App 一样从桌面图标打开。

- `site/`：静态页面，包括 `index.html`、`app.js`、`style.css`、`sw.js`(离线缓存)、`manifest.webmanifest` 和 `icons/`。
- `build_data.py`：从 Supabase 和 `sejourn.ics` 导出能公开的数据，生成 `site/data.json`(不进 git)。
- `.github/workflows/pwa_deploy.yml`：先生成数据，再部署到 Cloudflare Pages。

## 放什么

- **首页**：同框海报(档案馆置顶的那条)、下一站、本周行程、最新简报、最新新闻、最新照片、那年今日、最近走过。
- **行程**：未来 60 天和过去 60 天。
  - 标题机翻成中文，原文小字附在下面。
  - 推测条目(`[AN_AUTO]` 等)不放。
  - 同人同日、写法不同的同一件事只留一条。
- **塞若内行程汇总**：「行程」页顶部的卡片点进去(二级页 `#missions`，不占底部 tab)。Streamlit 那页的手机版：地图(点城市可筛选)、每一天在哪、全部行程。代码在 `site/missions.js`；数据由 `build_data.py` 从 `data/sejourne_missions.json` 导成 `missions.json`(不进 git)；底图 `map.json` 由 `build_map.py` 生成(进 git)。
- **大事记**：顶部切换 两人(默认)/ 塞若内 / 阿塔尔。单人的不放自动同步的「🗓️ 日常行程」(`source="行程同步"`，「行程」页已有)，管理员改成别的类型就会显示。首页海报、那年今日、月历浅红格、访客提醒只用两人的。
- **相册**：`images` 里 `miniapp=true` 的照片(照片机器人收的，或图库页点了「📱 放进网页相册」的)，顶部按 全部 / SS / GA 筛(两人同框的在 SS、GA 下都出现)，下面一排自由标签，可叠加。标签存在 `album` 列，多个用空格隔开，规则见 `telegram-bot/photo_tags.py`。`#album/标签名` 可直达。`私下照片` 永远不放。
- **新闻**：读 `news` 表，和 Telegram 推送同步(每 30 分钟，`push.py` 抓到新的就入库，网页随后重新部署)。阿塔尔最近 7 天，两人最近 30 天，塞若内标题点名的 30 天、只在正文提到的 7 天；标题机翻，点开跳原文；同一件事多家报道合并成一条。首页简报下面放 3 条，7 天内有两人的新闻就排第一。
- **提醒与关于**(右上角圆章)：访客提醒开关、添加到主屏幕的说明、免责声明。图标由 `build_icons.py` 生成。
- **每日简报**：首页显示最新一份，「往期 ›」能看最近 14 天。写好后自动发布，有错在后台「📝 每日简报」页(或照片机器人里)删改、撤下，见 `telegram-bot/README.md`。
- 网页不受小程序审核约束，所以涉华内容照常放；国名就写正常名字（不换国旗 emoji）。

## 新访客指引

第一次打开自动来一次(`site/tour.js`)：页面变暗、亮出要点的地方，访客真的点了才走下一步(认颜色 → 放到桌面 → 行程 → 日历/列表切换 → 点一天 → 当天行程 → 另外三页 → 下拉更新 → 圆章 → 提醒)。可以跳过；「提醒与关于」页的「再看一遍使用指引」随时重看。某一步的目标不在页面上就自动跳过。

- 以前来过的人不弹(看浏览器里有没有 service worker)。看没看过记在本机 `localStorage` 的 `tour`。
- iPhone 桌面图标和 Safari 不共用存储，第一次从图标打开时只走最后三步(下拉更新、提醒)。
- 改了标签页、月历、圆章的结构或配色，记得同步改里面的选择器和文字。

## 访客提醒(Web Push)

访客点右上角圆章，在「🔔 提醒」自己开启、勾选：两人有新动态 / 节目开始前 / 每日简报。发送逻辑和规则见 `visitor_push.py` 顶部说明。

- 第一次用：在 Supabase SQL Editor 跑一次 `scripts/sql/2026-12_push.sql`，再手动跑一次「PWA build & deploy」。密钥和 Cloudflare 变量都自动生成、写入。没建表时网页不显示开关，其它照常。
- 开播提醒只认**标题里写了时间**的行程(`18h`、`8h30`、`20:15`，巴黎时间)。
- iPhone 要 iOS 16.4 以上，且必须从主屏幕图标打开；安卓靠谷歌推送服务，国内手机多半收不到。
- `push_config` 里是签名私钥：别加进备份，也别删；删了所有访客都要重新开启。

## 管理员登录

「提醒与关于」页(右上角圆章)最下面「管理员登录」，只有一个密码，和 Streamlit 后台的账号无关。登录后每个标签页都能改；改动自己马上看到，访客等下次部署(约 30 分钟)。接口 `functions/api/admin.js`，前端 `site/admin.js`。

| 标签页 | 能做什么 |
| --- | --- |
| 首页 | 海报左上角 ✏️：换一条置顶、恢复自动、编辑这条。其余内容来自各标签页 |
| 行程 | 添加、改、删 |
| 新闻 | 添加、改中文标题和人物、删(删过的不会再被自动抓回来) |
| 大事记 | 添加、改、删、放到首页海报 |
| 相册 | 选了人物或标签后可批量改人物、来源，加 / 去标签(改名 = 加新的、去旧的)，移出网页；点开大图后可改单张、移出、删除。「没标人物」只有管理员看得到。加照片仍走照片机器人 |
| 每日简报 | 按行删、改文字、撤下 |

「塞若内行程汇总」是官方报销表，不能在网页上改。

- 设密码 / 换密码：GitHub 仓库 Settings → Secrets and variables → Actions，`PWA_ADMIN_PASSWORD`(至少 12 位)，再手动跑一次「PWA build & deploy」。换了密码，旧的登录全部失效。
- 登录保持 30 天；15 分钟内输错 15 次会锁 15 分钟。操作和输错都记进 `audit_log`(操作人「手机网页」)。

## 第一次部署(Cloudflare，免费)

1. 登录 Cloudflare 后台。右上角头像 → My Profile → **API Tokens** → Create Token → 选模板「**Edit Cloudflare Workers**」，或者自定义一个只给 **Account · Cloudflare Pages · Edit** 权限的 token。
2. 在后台首页右侧(或者任一域名的概览页)复制 **Account ID**。
3. GitHub 仓库 → Settings → Secrets and variables → Actions，新增两个 secret：`CLOUDFLARE_API_TOKEN` 和 `CLOUDFLARE_ACCOUNT_ID`。
4. 把分支合并到 main，然后在 Actions 里手动跑一次「PWA build & deploy」。第一次会自动建 Pages 项目 `sa-archive`，网址一般是 **https://sa-archive.pages.dev**(`pages.dev` 子域名全球唯一，若已被别人占用，Cloudflare 会自动加一段后缀，以部署日志里打印的网址为准)。
5. 不用另配定时：它跟在「Telegram realtime push」(每 30 分钟)后面自动跑。

国内能不能打开：`pages.dev` 在国内时好时坏。如果太慢，可以买一个自己的域名绑到这个 Pages 项目上，大约 10 美元一年，会稳一些。

## 本地预览

```bash
SUPABASE_URL=... SUPABASE_SERVICE_KEY=... python3 pwa/build_data.py
cd pwa/site && python3 -m http.server 8000   # 打开 http://localhost:8000
```
