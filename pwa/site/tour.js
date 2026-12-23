// 新访客教程:第一次打开自动弹一次,之后从「提醒与关于」页随时能重看。
// 用到 app.js 的 IOS / STANDALONE,只在函数里引用(本文件先加载)。
"use strict";

// 以前来过的人浏览器里已经有 service worker 在管这个页面,不当新访客。要在 app.js 注册之前读
const TOUR_OLD = !!navigator.serviceWorker?.controller;

function installHTML() {
  const ios = "iPhone：用 Safari 打开 → 点「分享」（没看到就先点「⋯」）→「添加到主屏幕」。";
  const and = "安卓：用 Chrome 打开 → 右上角菜单 →「添加到主屏幕」或「安装应用」。";
  return `${/MicroMessenger/i.test(navigator.userAgent) ? "你现在在微信里：先点右上角「⋯」，选择在浏览器中打开。<br>" : ""}${ios}<br>${and}`;
}

function tourSteps() {
  const li = (k, v) => `<li><b>${k}</b><span>${v}</span></li>`;
  const day = (n, cls, dots) => `<span class="${cls}"><em>${n}</em><span class="dots">${dots.map(p => `<i><b class="bg-${p}"></b></i>`).join("")}</span></span>`;
  const remind = `<h2>有新动态时提醒你</h2>
    <div class="tour-pic"><img src="icons/mark.svg" alt="" width="72" height="72"></div>
    <p>点右上角的圆章，可以开启提醒：两人有新动态、节目开始前、每日简报，想收哪种勾哪种。</p>
    ${IOS && !STANDALONE ? "<p>iPhone 要先添加到主屏幕，再从桌面图标打开，才能开启。</p>" : ""}`;
  return [
    `<h2>欢迎来到 S&amp;A 档案馆</h2>
      <div class="tour-pic"><img src="icons/icon-192.png" alt="" width="96" height="96"></div>
      <p>这里整理塞若内（SS）和阿塔尔（GA）的公开行程、新闻和照片。看颜色就知道是谁：</p>
      <div class="tour-who">${["ss", "ga", "sa"].map(p => `<span><b class="bg-${p}"></b>${WHO[p]}</span>`).join("")}</div>`,
    `<h2>底部五个页面</h2><ul class="tour-list">
      ${li("首页", "下一站、本周行程、最新简报和照片")}
      ${li("行程", "过去和接下来的公开行程")}
      ${li("新闻", "中文标题是机器翻译，点开看原文")}
      ${li("大事记", "两人的时刻，也能切换看单人的")}
      ${li("相册", "按人物和标签找照片，点开看大图")}</ul>`,
    `<h2>行程月历怎么看</h2>
      <div class="cal-grid tour-cal" aria-hidden="true">${day(8, "", [])}${day(9, "", ["ss"])}${day(10, "", ["ga"])}${day(11, "sa", ["ss", "ga"])}${day(12, "sel", ["ss"])}${day(13, "", [])}${day(14, "", ["ga"])}</div>
      <p>圆点表示那天有行程，蓝色是塞若内，金色是阿塔尔。浅粉色的日子有两人大事记。</p>
      <p>点某一天看当天行程，左右划翻月。右上角可以换成列表。</p>`,
    STANDALONE ? "" : `<h2>放到手机桌面</h2>
      <div class="tour-pic"><img src="icons/icon-192.png" alt="" width="72" height="72"></div>
      <p>添加后从桌面图标打开，就像一个 App。</p><p>${installHTML()}</p>`,
    remind,
  ].filter(Boolean);
}

function openTour(onlyLast) {
  const d = $("#tour"), steps = tourSteps().slice(onlyLast ? -1 : 0), last = steps.length - 1;
  d.innerHTML = `<div class="tour-track">${steps.map(s => `<section>${s}</section>`).join("")}</div>
    <div class="tour-dots" aria-hidden="true">${last ? steps.map(() => "<i></i>").join("") : ""}</div>
    <div class="tour-btns"><button class="ghost" data-t="skip"></button><button data-t="next"></button></div>`;
  const track = d.querySelector(".tour-track"), [skip, next] = d.querySelectorAll("button");
  let at = -1;
  const sync = () => {
    const i = Math.min(last, Math.round(track.scrollLeft / (track.clientWidth || 1)));
    if (i === at) return;
    at = i;
    d.querySelectorAll(".tour-dots i").forEach((x, n) => x.classList.toggle("on", n === i));
    [...track.children].forEach((s, n) => (s.inert = n !== i));   // 读屏只读当前这页
    skip.textContent = i === last ? "去设置提醒" : "跳过";
    next.textContent = i === last ? "开始看" : "下一步";
  };
  track.onscroll = sync;
  skip.onclick = () => { d.close(); if (at === last) location.hash = "#me"; };
  next.onclick = () => (at === last ? d.close() : track.scrollTo({ left: (at + 1) * track.clientWidth, behavior: "smooth" }));
  d.showModal();
  sync();
  d.tabIndex = -1;
  d.focus();   // 默认会聚焦第一个按钮,显示一圈黑框
}

function tourFirst() {
  try {
    if (localStorage.getItem("tour")) return;
    localStorage.setItem("tour", "1");
  } catch { return; }   // 存不了就别弹,免得每次打开都弹
  // iPhone 桌面版和 Safari 不共用存储,会再算一次「第一次」:教程在 Safari 里看过了,这里只讲提醒
  if (!TOUR_OLD && $("#tour").showModal) openTour(IOS && STANDALONE);
}
