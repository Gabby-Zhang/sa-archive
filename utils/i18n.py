"""
UI 国际化（中/英）工具。
用法：from utils.i18n import t
      st.title(t("timeline_title"))
"""

_S = {
    # ── App / Sidebar ─────────────────────────────────────
    "app_title":        {"zh": "🗂️ S&A 档案馆",          "en": "🗂️ S&A Archive"},
    "light_mode":       {"zh": "☀️ 日间模式",             "en": "☀️ Light mode"},

    # ── Navigation ────────────────────────────────────────
    "nav_home":         {"zh": "首页",                    "en": "Home"},
    "nav_timeline":     {"zh": "大事记",                  "en": "Timeline"},
    "nav_news":         {"zh": "新闻",                    "en": "News"},
    "nav_schedule":     {"zh": "行程日历",                "en": "Schedule"},
    "nav_profiles":     {"zh": "人物档案",                "en": "Profiles"},
    "nav_archives":     {"zh": "往期新闻",                "en": "News Archive"},
    "nav_resources":    {"zh": "资源导航",                "en": "Resources"},
    "nav_team":         {"zh": "团队成员",                "en": "Team"},
    "nav_election":     {"zh": "选举参考",                "en": "Elections"},
    "nav_media":        {"zh": "媒体光谱",                "en": "Media Spectrum"},
    "nav_gallery":      {"zh": "图库",                    "en": "Gallery"},
    "nav_files":        {"zh": "文件存档",                "en": "File Archive"},
    "nav_audit":        {"zh": "操作记录",                "en": "Audit Log"},
    "nav_digest":       {"zh": "每日简报审核",            "en": "Daily Digest"},
    "nav_missions":     {"zh": "塞若内行程汇总",          "en": "Séjourné Missions"},

    # ── Common ────────────────────────────────────────────
    "all":              {"zh": "全部",                    "en": "All"},
    "person_label":     {"zh": "人物",                    "en": "Person"},
    "year_label":       {"zh": "年份",                    "en": "Year"},
    "show_count":       {"zh": "显示条数",                "en": "Show"},
    "search_label":     {"zh": "🔍 搜索关键词",           "en": "🔍 Search"},
    "search_ph":        {"zh": "输入关键词…",             "en": "Enter keywords…"},
    "no_data":          {"zh": "暂无数据",                "en": "No data"},
    "type_label":       {"zh": "类型",                    "en": "Type"},

    # ── 首页 ─────────────────────────────────────────────
    "home_subtitle":    {"zh": "Le Parcours de Séjourné et Attal — 持续建设中",
                         "en": "Le Parcours de Séjourné et Attal — ongoing"},
    "home_stats":       {"zh": "📊 档案馆概览",           "en": "📊 Archive Overview"},
    "stat_events":      {"zh": "📅 大事记条目",           "en": "📅 Timeline entries"},
    "stat_news":        {"zh": "📰 新闻条目",             "en": "📰 News items"},
    "stat_files":       {"zh": "📁 上传文件",             "en": "📁 Files"},
    "stat_images":      {"zh": "🖼️ 图库图片",            "en": "🖼️ Gallery images"},
    "home_hint":        {"zh": "👈 使用左侧导航栏切换各个板块",
                         "en": "👈 Use the left sidebar to navigate"},
    "ss_role":          {"zh": "🇪🇺 欧盟委员会执行副主席 · 工业战略专员",
                         "en": "🇪🇺 Executive VP, EU Commission · Industrial Strategy"},
    "ss_bio":           {"zh": ("1985年生，法国政治人物，复兴党（RE）创始成员之一。<br>"
                                "曾任欧洲议会议员（2019–2024）、欧洲议会复兴党团主席、"
                                "法国外交部长（2024）。<br>现任欧盟委员会执行副主席。"),
                         "en": ("Born 1985. French politician, co-founder of Renaissance (RE).<br>"
                                "Former MEP (2019–2024), President of the Renew Europe group, "
                                "Foreign Minister of France (2024).<br>"
                                "Currently Executive VP of the European Commission.")},
    "ga_role":          {"zh": "🏛️ 法国国民议会议员 · 复兴党（RE）主席",
                         "en": "🏛️ Member of the French National Assembly · President of Renaissance (RE)"},
    "ga_bio":           {"zh": ("1989年生，法国迄今最年轻的总理（2024年1月–9月）。<br>"
                                "曾任教育部长、预算部长、政府发言人。<br>"
                                "现任复兴党主席及国民议会议员（上塞纳省）。"),
                         "en": ("Born 1989. France's youngest ever Prime Minister (Jan–Sep 2024).<br>"
                                "Former Minister of Education, Budget Minister, Government Spokesperson.<br>"
                                "Currently President of Renaissance and MP for Hauts-de-Seine.")},
    "campaign_label":   {"zh": "🗳️ Attal Président · 2027年法国总统竞选账号",
                         "en": "🗳️ Attal Président · 2027 French presidential campaign"},
    "home_days_since":  {"zh": "距上次同框",              "en": "Days since last S&A moment"},
    "home_days_unit":   {"zh": "天",                      "en": "days"},
    "home_today_sa":    {"zh": "就是今天 💗",             "en": "Today 💗"},
    "home_latest_sa":   {"zh": "💗 上一次同框",           "en": "💗 Last S&A moment"},
    "home_latest_update":{"zh": "🆕 最新动态",             "en": "🆕 Latest update"},
    "home_no_sa":       {"zh": "暂无同框记录",            "en": "No S&A moments yet"},
    "home_otd":         {"zh": "📅 历史上的今天",         "en": "📅 On this day"},
    "home_otd_empty":   {"zh": "往年的今天暂无记录",      "en": "Nothing on this day in past years"},
    "home_next_anniv":  {"zh": "🎂 下一个纪念日",         "en": "🎂 Next anniversary"},
    "home_anniv_today": {"zh": "就是今天！",              "en": "Today!"},
    "home_days_later":  {"zh": "天后",                    "en": "days away"},

    # ── 交织时间轴 ────────────────────────────────────────
    "nav_weave":        {"zh": "交汇时刻",                "en": "Crossing Paths"},
    "weave_title":      {"zh": "💞 交汇时刻",             "en": "💞 Crossing Paths"},
    "weave_caption":    {"zh": "两条平行线与它们的每一次交汇 · 左 Séjourné · 右 Attal · 中间是同框",
                         "en": "Two parallel paths and every crossing · Séjourné left · Attal right · S&A in the middle"},
    "weave_only_sa":    {"zh": "💗 只看同框",             "en": "💗 S&A moments only"},
    "weave_entries":    {"zh": "条记录",                  "en": "entries"},

    # ── 大事记 ────────────────────────────────────────────
    "timeline_title":   {"zh": "📅 大事记时间轴",         "en": "📅 Timeline"},
    "timeline_caption": {"zh": "记录 Attal 与 Séjourné 的重要事件与新闻",
                         "en": "Key events and news about Attal and Séjourné"},
    "timeline_empty":   {"zh": "没有符合条件的大事记条目", "en": "No matching entries"},
    "timeline_export":  {"zh": "📥 导出 Excel",           "en": "📥 Export Excel"},
    "timeline_export_file": {"zh": "大事记.xlsx",         "en": "timeline.xlsx"},
    "related_links":    {"zh": "相关内容",                "en": "Related links"},
    "no_related":       {"zh": "暂无相关内容",            "en": "No related links yet"},
    "read_more":        {"zh": "查看详情",                "en": "Details"},

    # ── 新闻 ─────────────────────────────────────────────
    "news_title":       {"zh": "📰 新闻档案",             "en": "📰 News"},
    "news_caption":     {"zh": "自动抓取 + 手动添加的新闻汇总",
                         "en": "Auto-fetched and manually added news"},
    "news_fetch_btn":   {"zh": "🔄 抓取最新新闻",         "en": "🔄 Fetch latest news"},
    "news_fetch_hint":  {"zh": "点击按钮从 Google News 抓取最新报道（每次约 30–60 条）",
                         "en": "Fetch latest reports from Google News (~30–60 per run)"},
    "news_vpn":         {"zh": ("🌐 部分新闻链接来自 Google News，"
                                "在中国大陆需要开启 **VPN 全局模式** 才能正常访问。"),
                         "en": ("🌐 Some links are from Google News and may require a VPN "
                                "in mainland China.")},
    "news_showing":     {"zh": "共显示",                  "en": "Showing"},
    "news_items":       {"zh": "条新闻",                  "en": "news items"},
    "news_empty":       {"zh": "暂无新闻，点击上方「抓取最新新闻」按钮开始收集。",
                         "en": "No news yet. Click 'Fetch latest news' to start."},
    "news_original":    {"zh": "🔗 原文",                 "en": "🔗 Source"},
    "news_archive_ph":  {"zh": "📦 archive.ph",          "en": "📦 archive.ph"},
    "news_archived":    {"zh": "🔓 removepaywall",        "en": "🔓 removepaywall"},

    # ── 行程日历 ─────────────────────────────────────────
    "missions_title":   {"zh": "✈️ 塞若内行程汇总",       "en": "✈️ Séjourné Missions"},
    "missions_caption": {"zh": "Séjourné 的欧委会出差记录（官方报销表）· 巴黎标红",
                         "en": "Séjourné's Commission missions (official expense reports) · Paris in red"},
    "schedule_title":   {"zh": "📆 行程日历",             "en": "📆 Schedule"},
    "schedule_caption": {"zh": "Séjourné 行程来自 GitHub ICS 文件 · Attal 行程由团队手动维护",
                         "en": "Séjourné schedule from GitHub ICS · Attal schedule maintained manually"},
    "schedule_ss_col":  {"zh": "🔵 Séjourné 行程",       "en": "🔵 Séjourné Schedule"},
    "schedule_ga_col":  {"zh": "🟡 Attal 行程",          "en": "🟡 Attal Schedule"},
    "sched_upcoming":   {"zh": "即将",                    "en": "Soon"},
    "sched_today":      {"zh": "今天",                    "en": "Today"},
    "sched_tomorrow":   {"zh": "明天",                    "en": "Tomorrow"},
    "sched_days":       {"zh": "天后",                    "en": "days"},
    "sched_past":       {"zh": "已结束",                  "en": "Past"},
    "sched_empty":      {"zh": "暂无日程",                "en": "No events"},
    "sched_load_err":   {"zh": "抓取失败",                "en": "Failed to load"},
    "sched_ss_src":     {"zh": "欧盟委员会官网 · 自动同步 · 每小时刷新",
                         "en": "EU Commission · auto-sync · hourly"},
    "sched_ga_src":     {"zh": "QAG质询提醒自动同步（周二/三）· 其他行程手动录入",
                         "en": "QAG reminders auto-synced from AN · manual entries for other events"},
    "sched_refresh":    {"zh": "强制刷新 Séjourné 日程",  "en": "Refresh"},
    "sched_loading":    {"zh": "正在读取日程…",           "en": "Loading…"},
    "sched_no_data":    {"zh": "暂无日程数据",            "en": "No schedule data"},
    "sched_upcoming_hdr": {"zh": "即将到来",              "en": "Upcoming"},
    "sched_no_upcoming":  {"zh": "暂无即将到来的行程",    "en": "No upcoming events"},
    "sched_past_hdr":   {"zh": "历史行程",                "en": "Past events"},
    "sched_no_entries": {"zh": "暂无行程记录",            "en": "No schedule entries"},
    "sched_lcp":        {"zh": "LCP 回放 – 议会电视台 Attal 出镜合集",
                         "en": "LCP replays – Attal on parliament TV"},
    "sched_ss_legend":  {"zh": "🇪🇺 例会·推测 = 按惯例推算的委员会例会（非官方确认）· 📷 影像库 = 据欧盟影像服务补录的活动 · 📰 新闻 = 新闻监控从报道里抽出的活动（自动抽取，可能有误）· 🏛️ 议会议程 = 议会委员会议程点名他 · 🏛️ 议会·可能 = 他分管的 ITRE/IMCO 开会 · 🇪🇺 理事会·推测 = 竞争力理事会（默认出席）",
                         "en": "🇪🇺 = inferred weekly College meeting (unofficial) · 📷 = activity from the EU AV Service · 📰 = activity extracted from news (automatic, may be off) · 🏛️ = EP committee (agenda names him / possible) · 🇪🇺 Council = Competitiveness Council (assumed)"},
    "sched_av_hdr":     {"zh": "欧盟影像库 · 会议线索",
                         "en": "EU Audiovisual · meeting clues"},
    "sched_av_hint":    {"zh": "欧盟影像服务收录的照片/视频，常含官方日历未列出的会议",
                         "en": "Photos/videos from the EU AV Service, often meetings not on the official calendar"},

    # ── 人物档案 ─────────────────────────────────────────
    "profiles_title":   {"zh": "👤 人物档案",             "en": "👤 Profiles"},
    "profiles_caption": {"zh": "家人、亲友团与个人喜好",  "en": "Family, circle & preferences"},
    "section_family":   {"zh": "👨‍👩‍👧 家人",               "en": "👨‍👩‍👧 Family"},
    "section_crew_ss":  {"zh": "🤝 普瓦捷帮",            "en": "🤝 Poitiers network"},
    "section_crew_ga":  {"zh": "🤝 亲友团",              "en": "🤝 Inner circle"},
    "section_prefs":    {"zh": "❤️ 个人喜好",            "en": "❤️ Preferences"},
    "section_links":    {"zh": "🔗 重要链接",             "en": "🔗 Key links"},
    "tab_ss":           {"zh": "🔵 Stéphane Séjourné",   "en": "🔵 Stéphane Séjourné"},
    "tab_ga":           {"zh": "🟡 Gabriel Attal",       "en": "🟡 Gabriel Attal"},

    # ── 往期新闻 ─────────────────────────────────────────
    "archives_title":   {"zh": "📜 往期新闻",             "en": "📜 News Archive"},
    "archives_caption": {"zh": "历史新闻存档 — 来自 GDELT 数据库及手动添加",
                         "en": "Historical news — from GDELT and manual entries"},
    "archives_empty":   {"zh": "暂无历史新闻。",          "en": "No archive news yet."},
    "multi_sources":    {"zh": "家媒体",                  "en": "sources"},
    "view_others":      {"zh": "查看另外",                "en": "View"},
    "more_sources":     {"zh": "家媒体的报道",            "en": "more sources"},

    # ── 媒体光谱 ─────────────────────────────────────────
    "media_title":      {"zh": "📊 媒体光谱",             "en": "📊 Media Spectrum"},
    "media_caption":    {"zh": "法国主流媒体的政治立场分布",
                         "en": "Political leaning of French media outlets"},

    # ── 文件存档 ─────────────────────────────────────────
    "files_title":      {"zh": "📁 文件存档",             "en": "📁 File Archive"},
    "files_caption":    {"zh": "书籍、传记、调查报告及相关文件",
                         "en": "Books, biographies, investigations and related documents"},
    "files_empty":      {"zh": "暂无文件。",              "en": "No files yet."},
    "file_open":        {"zh": "📂 打开",                 "en": "📂 Open"},
    "file_type_label":  {"zh": "文件类型",                "en": "File type"},
    "file_qr_view":     {"zh": "📱 查看百度网盘二维码",   "en": "📱 View Baidu Netdisk QR code"},

    # ── 图库 ─────────────────────────────────────────────
    "gallery_title":    {"zh": "🖼️ 图库",                "en": "🖼️ Gallery"},
    "gallery_latest":   {"zh": "📸 最新图片动态",         "en": "📸 Latest photo finds"},
    "gallery_no_data":  {"zh": "暂无数据",                "en": "No data yet"},
    "gallery_links":    {"zh": "张直链",                  "en": "direct links"},
    "pg_prev":          {"zh": "◀ 上一页",                "en": "◀ Prev"},
    "pg_next":          {"zh": "下一页 ▶",                "en": "Next ▶"},
    "gallery_caption":  {"zh": "照片、截图存档 — 图片存于 Google Drive",
                         "en": "Photos and screenshots — stored on Google Drive"},

    # ── 资源导航 ─────────────────────────────────────────
    "resources_title":  {"zh": "🔗 资源导航",             "en": "🔗 Resources"},
    "res_tab_official": {"zh": "📌 官方链接",             "en": "📌 Official links"},
    "res_tab_images":   {"zh": "🖼️ 图库来源",            "en": "🖼️ Image sources"},
    "res_tab_tools":    {"zh": "🛠️ 小工具",              "en": "🛠️ Tools"},
    "res_official_pages": {"zh": "官方页面",              "en": "Official pages"},
    "res_regular":      {"zh": "固定露面场合",            "en": "Regular appearances"},
    "res_videos":       {"zh": "视频回放",                "en": "Video replays"},
    "res_lcp_caption":  {"zh": "议会电视台",              "en": "parliament TV channel"},
    "res_paid":         {"zh": "付费图库",                "en": "Paid archives"},
    "res_paid_hint":    {"zh": "需要订阅，非购买下载的图片会带水印，不同地区图片会有所差异",
                         "en": "Subscription required; downloaded images may have watermarks and vary by region."},
    "res_free":         {"zh": "官方免费图库",            "en": "Official free archives"},

    # ── 团队成员 ─────────────────────────────────────────
    "team_title":       {"zh": "🏛️ 团队成员",            "en": "🏛️ Team"},

    # ── 选举参考 ─────────────────────────────────────────
    "election_title":   {"zh": "🗳️ 选举参考",            "en": "🗳️ Elections"},
}


def t(key: str) -> str:
    """根据当前语言返回对应字符串。"""
    import streamlit as st
    lang = st.session_state.get("lang", "zh")
    entry = _S.get(key)
    if entry is None:
        return key
    return entry.get(lang) or entry.get("zh", key)


# ── DB 内容翻译对照表（profile_items key / resources name）─────────────────
# 数据库里以中文存储，英文模式下展示英文
DB_LABEL_EN: dict[str, str] = {
    # profile_items — links section
    "欧委会官方页面":             "EU Commission page",
    "欧委会官方页面（EC）":       "EU Commission page (EC)",
    "欧委会新闻室":               "EU Commission Newsroom",
    "欧委会新闻室（每周行程）":   "EU Newsroom (weekly schedule)",
    "利益申报":                   "Asset declaration",
    "利益申报（HATVP）":          "Asset declaration (HATVP)",
    "国民议会页面":               "National Assembly page",
    "国民议会页面（AN）":         "National Assembly page (AN)",
    "复兴党官网":                 "Renaissance party website",
    "复兴党官网（RE）":           "Renaissance party (RE)",
    # resources — regular appearances
    "每周三：欧委会例会":         "Every Wednesday: EU Commission meeting",
    "每周二：一般固定 EPR 小组会":"Every Tuesday: EPR group meeting",
    "国民议会会期：每周出席":     "National Assembly sessions: weekly attendance",
    "粉丝行程追踪账号：@GAttalActu（X平台）": "Fan schedule tracker: @GAttalActu (X)",
}


def tlabel(chinese_label: str) -> str:
    """翻译 DB 里存的中文标签；英文模式下查字典，找不到则原样返回。"""
    import streamlit as st
    if st.session_state.get("lang") != "en":
        return chinese_label
    return DB_LABEL_EN.get(chinese_label, chinese_label)
