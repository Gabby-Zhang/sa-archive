# S&A 档案馆 · 手机网页(PWA)

原来想做的微信小程序改成了手机网页：不用实名、不用备案。用手机浏览器打开，点「添加到主屏幕」以后，就跟 App 一样从桌面图标打开。

- `site/`：静态页面，包括 `index.html`、`app.js`、`style.css`、`sw.js`(离线缓存)、`manifest.webmanifest` 和 `icons/`。
- `build_data.py`：从 Supabase 和 `sejourn.ics` 导出能公开的数据，生成 `site/data.json`(不进 git)。
- `.github/workflows/pwa_deploy.yml`：先生成数据，再部署到 Cloudflare Pages。

## 放什么

- **首页**：同框海报(档案馆置顶的那条)、下一站、本周行程、最新照片合集、那年今日、最近走过。
- **行程**：未来 60 天和过去 14 天。
  - 标题机翻成中文，原文小字附在下面。
  - 推测条目(`[AN_AUTO]` 等)不放。
  - 同人同日、写法不同的同一件事只留一条。
- **塞若内行程汇总**：「行程」页顶部的卡片点进去(二级页 `#missions`，不占底部 tab)。Streamlit 那页的手机版：地图(点城市可筛选)、每一天在哪、全部行程。代码在 `site/missions.js`；数据由 `build_data.py` 从 `data/sejourne_missions.json` 导成 `missions.json`(不进 git)；底图 `map.json` 由 `build_map.py` 生成(进 git)。
- **大事记**：只收 `person` 为 `S&A` 或 `两人` 的条目。
- **相册**：`images` 里 `miniapp=true` 的照片(照片机器人收的，或图库页点了「📱 放进网页相册」的)，按 `album`(`#标签`)分合集。`私下照片` 永远不放。
- **我的**：那年今日、添加到主屏幕的说明、免责声明。
- **每日简报**：首页显示最新一份，「往期 ›」能看最近 14 天。写好后自动发布，有错在后台「📝 每日简报」页(或照片机器人里)删改、撤下，见 `telegram-bot/README.md`。
- 网页不受小程序审核约束，所以涉华内容照常放；国名就写正常名字（不换国旗 emoji）。

## 第一次部署(Cloudflare，免费)

1. 登录 Cloudflare 后台。右上角头像 → My Profile → **API Tokens** → Create Token → 选模板「**Edit Cloudflare Workers**」，或者自定义一个只给 **Account · Cloudflare Pages · Edit** 权限的 token。
2. 在后台首页右侧(或者任一域名的概览页)复制 **Account ID**。
3. GitHub 仓库 → Settings → Secrets and variables → Actions，新增两个 secret：`CLOUDFLARE_API_TOKEN` 和 `CLOUDFLARE_ACCOUNT_ID`。
4. 把分支合并到 main，然后在 Actions 里手动跑一次「PWA build & deploy」。第一次会自动建 Pages 项目 `sa-archive`，网址一般是 **https://sa-archive.pages.dev**(`pages.dev` 子域名全球唯一，若已被别人占用，Cloudflare 会自动加一段后缀，以部署日志里打印的网址为准)。
5. 在 cron-job.org 加一条每 30 分钟的任务，打这个 workflow 的 `workflow_dispatch`，body 填 `{"ref":"main"}`，做法跟其它任务一样。

国内能不能打开：`pages.dev` 在国内时好时坏。如果太慢，可以买一个自己的域名绑到这个 Pages 项目上，大约 10 美元一年，会稳一些。

## 本地预览

```bash
SUPABASE_URL=... SUPABASE_SERVICE_KEY=... python3 pwa/build_data.py
cd pwa/site && python3 -m http.server 8000   # 打开 http://localhost:8000
```
