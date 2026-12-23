// 新访客交互指引:在真实页面上变暗、亮出要点的地方,访客真的点了才走下一步。
// 第一次打开自动来一次,之后从「提醒与关于」页随时能重看。改了页面布局要顺手看一眼这里的选择器和文字。
// 用到 app.js 的变量,只在函数里引用(本文件先加载)。
"use strict";

// 以前来过的人浏览器里已经有 service worker 在管这个页面,不当新访客。要在 app.js 注册之前读
const TOUR_OLD = !!navigator.serviceWorker?.controller;

// mine=true:只讲访客这台手机的做法(电脑上两种都讲)
function installHTML(mine) {
  const ios = "iPhone：用 Safari 打开 → 点「分享」（没看到就先点「⋯」）→「添加到主屏幕」。";
  const and = "安卓：用 Chrome 打开 → 右上角菜单 →「添加到主屏幕」或「安装应用」。";
  const how = !mine ? [ios, and] : IOS ? [ios.slice(7)] : /Android/.test(navigator.userAgent) ? [and.slice(3)] : [ios, and];
  return `${/MicroMessenger/i.test(navigator.userAgent) ? "你现在在微信里：先点右上角「⋯」，选择在浏览器中打开。<br>" : ""}${how.join("<br>")}`;
}

// at():要亮出的选择器(能匹配多个,一起框住);tap=要访客点它;btn=气泡里的按钮(默认「下一步」)。找不到目标的步骤自动跳过
function tourSteps() {
  const tab = t => `.tabs [data-tab=${t}]`;
  return [
    { btn: "开始", html: `<h2>欢迎关注 S<svg viewBox="0 0 24 24" role="img" aria-label="爱心"><path d="M12 21S2 14.5 2 8a5.5 5.5 0 0 1 10-3.2A5.5 5.5 0 0 1 22 8c0 6.5-10 13-10 13z"/></svg>A 档案馆</h2><p>先认一下颜色：</p>
      <div class="tour-who">${["ss", "ga", "sa"].map(p => `<span><b class="bg-${p}"></b>${WHO[p]}</span>`).join("")}</div>` },
    !STANDALONE && { btn: "知道了", html: `<h2>建议放到手机桌面</h2><p>以后点图标就能打开，还能开启提醒，不错过新动态。</p>
      <p class="tour-how">${installHTML(true)}</p><p>想看完再弄也行，方法在右上角圆章里。</p>` },
    { at: () => tab("sched"), tap: 1, html: "<p>点这里看<b>行程</b></p>" },
    { at: () => "#view .seg", btn: "知道了", html: "<p>行程有两种看法：<b>日历</b>看整月，<b>列表</b>按日期一条条往下看</p>" },
    { at: tourDay, tap: 1, html: "<p>圆点表示那天有行程，浅粉色的日子有两人大事记。<b>点一下这天试试</b></p>" },
    { at: () => "#cal + .sec", btn: "知道了", html: "<p>当天的行程就显示在这里。在月历上左右划可以翻月。</p>" },
    { at: () => ["news", "events", "album"].map(tab).join(), btn: "知道了",
      html: "<p><b>新闻</b>：中文标题是机翻，点开看原文（原链接可能需要梯子）<br><b>大事记</b>：两人的时刻<br><b>相册</b>：按人物和标签找照片</p>" },
    { id: "pull", btn: "知道了", html: `<h2>下拉更新</h2><div class="tour-pull" aria-hidden="true"><i>↓</i></div>
      <p>想看最新内容，在页面最上面<b>往下拉</b>，松手就更新。内容大约每半小时更新一次。</p>` },
    { at: () => "#mark", tap: 1, html: "<p>最后点一下圆章，开启<b>提醒</b>，不错过两人的新动态</p>" },
    { at: () => "#view > .install:first-child", btn: "完成",
      html: IOS && !STANDALONE ? "<p>把网页放到桌面后（方法就在下面），从桌面图标打开，再到这里开启提醒。</p>"
        : `<p>两人有新动态、节目开始前、每日简报：想收哪种勾哪种，再点「开启提醒」。${STANDALONE ? "" : "放到桌面的方法在下面。"}</p>` },
  ].filter(Boolean);
}

// 挑一个有圆点、还没选中的日子:先找今天以后的,没有再往前找
function tourDay() {
  const ds = [...document.querySelectorAll("#cal .cal-grid button:not(.sel)")].filter(b => b.querySelector(".dots b")).map(b => b.dataset.day);
  const d = ds.find(x => x > iso(today())) || ds.pop();
  return d ? `#cal .cal-grid [data-day="${d}"]` : "";
}

function openTour(from = 0) {
  const box = $("#tour"), steps = tourSteps(), page = document.querySelectorAll(".top, #view, .tabs");
  if (!box.hidden) return;
  box.innerHTML = `<button class="tour-hole" aria-label="点这里"></button><div class="tour-tip" role="dialog" aria-label="使用指引" tabindex="-1"></div>`;
  const hole = box.querySelector(".tour-hole"), tip = box.querySelector(".tour-tip");
  let n = from - 1, st, sel, seen, since, last;
  schedWho = "all"; schedView = "cal";
  page.forEach(e => (e.inert = true));   // 只能点亮出来的地方
  box.hidden = false;

  const end = () => { box.hidden = true; box.innerHTML = ""; page.forEach(e => (e.inert = false)); };
  const next = () => {
    if (++n >= steps.length) return end();
    st = steps[n]; sel = ""; seen = false; since = Date.now(); last = "";
    tip.innerHTML = `${st.html}<div class="tour-foot"><span class="tour-n">${n - from + 1} / ${steps.length - from}</span>
      ${n < steps.length - 1 ? `<button class="ghost" data-t="skip">跳过</button>` : ""}<button data-t="next">${st.btn || "下一步"}</button></div>`;
    tip.style.visibility = hole.style.visibility = "hidden";
    hole.disabled = !st.tap;
    hole.classList.toggle("tap", !!st.tap);
  };
  // 每帧量一次位置:换页、数据刷新、转屏、滚动都跟得上
  const frame = () => {
    if (box.hidden) return;
    requestAnimationFrame(frame);
    let r = null;
    if (st.at) {
      sel = sel || st.at();
      const els = sel ? [...document.querySelectorAll(sel)].filter(e => e.offsetWidth) : [];
      if (!els.length) { if (Date.now() - since > 600) next(); return; }
      const rect = () => { const b = els.map(e => e.getBoundingClientRect()); return { l: Math.min(...b.map(x => x.left)), t: Math.min(...b.map(x => x.top)), r: Math.max(...b.map(x => x.right)), b: Math.max(...b.map(x => x.bottom)) }; };
      r = rect();
      if (!seen && els[0].closest("#view") && (r.t < 70 || r.b > innerHeight - (r.b - r.t > 100 ? 240 : 70))) { scrollBy(0, r.t - Math.min(120, innerHeight * .2)); r = rect(); }
      r.b = Math.min(r.b, r.t + innerHeight * .5);   // 当天行程很多时只框前面一截
    }
    const key = JSON.stringify([r, innerWidth, innerHeight]);
    if (key === last) return;
    last = key;
    const pad = 5, w = tip.offsetWidth, h = tip.offsetHeight, W = innerWidth, H = innerHeight;
    const l = r ? Math.max(3, r.l - pad) : W / 2, t = r ? Math.max(3, r.t - pad) : H / 2, R = r ? Math.min(W - 3, r.r + pad) : l, B = r ? Math.min(H - 3, r.b + pad) : t;
    Object.assign(hole.style, { left: l + "px", top: t + "px", width: R - l + "px", height: B - t + "px", visibility: "visible" });
    const top = !r ? (H - h) / 2 : B + 14 + h < H - 10 ? B + 14 : t - 14 - h;
    Object.assign(tip.style, { left: Math.max(12, Math.min(W - w - 12, (l + R - w) / 2)) + "px", top: Math.max(10, Math.min(H - h - 10, top)) + "px", visibility: "visible" });
    if (!seen) { seen = true; tip.focus({ preventScroll: true }); }
  };
  box.onclick = e => {
    const b = e.target.closest("button");
    if (b && b.dataset.t === "skip") end();
    else if (b) { const el = st.tap && sel && $(sel); el && el.click(); next(); }   // 点亮框或「下一步」都一样,「下一步」替访客点
    else if (e.target === box && st.tap) { hole.classList.remove("tap"); void hole.offsetWidth; hole.classList.add("tap"); }   // 点错地方:再闪一下
  };
  box.onkeydown = e => { if (e.key === "Escape") end(); };
  next();
  frame();
}

// 数据加载好以后再开始(月历要有内容)。tour:0=来了还没看上,1=看过
function tourFirst() {
  const v = store("tour");
  if (v === 1 || (TOUR_OLD && v === null)) return;
  store("tour", 0);
  if (store("tour") !== 0 || !DATA) return;   // 存不了就别弹,免得每次打开都弹
  store("tour", 1);
  // iPhone 桌面版和 Safari 不共用存储,会再算一次「第一次」:指引在 Safari 里看过了,这里只讲下拉更新和提醒
  openTour(IOS && STANDALONE ? tourSteps().findIndex(s => s.id === "pull") : 0);
}
