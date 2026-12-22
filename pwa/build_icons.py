"""
生成网页图标(圆章:天蓝底 + 粉圈 + S♥A,Montserrat Bold)。改图标时才在本机跑,产物进 git。

  pip install fonttools brotli cairosvg
  npm pack @fontsource/montserrat   # 解压后取 files/montserrat-latin-700-normal.woff2(OFL 授权)
  python3 pwa/build_icons.py <那个 woff2>

字母转成了路径,网页不用加载字体。mark.svg 是顶栏圆章;PNG 是桌面图标(整块蓝底,系统自己裁圆角)和 favicon。
"""
import pathlib
import sys

import cairosvg
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ICONS = pathlib.Path(__file__).resolve().parent / "site" / "icons"
BLUE, RING, PINK, WHITE = "#4676BC", "#FFC6D8", "#FFB3CB", "#FFFFFF"
# 画布 100×100。字高 20,爱心宽 HEART_W;A 上窄下宽,所以右边间距要比左边小,看起来才一样
CAP, BASE = 20, 60
HEART_W, HEART_SCALE, HEART_Y = 17.28, .64, 49.6
GAP_S, GAP_A = 2.6, -.8
HEART = "M50 63C38 54 36.5 48.5 36.5 45.3a6.9 6.9 0 0 1 13.5-2 6.9 6.9 0 0 1 13.5 2C63.5 48.5 62 54 50 63Z"


def letters(font):
    gs, cmap = font.getGlyphSet(), font.getBestCmap()
    box = {}
    for ch in "SA":
        bp = BoundsPen(gs)
        gs[cmap[ord(ch)]].draw(bp)
        box[ch] = bp.bounds
    k = CAP / box["A"][3]
    width = {ch: (b[2] - b[0]) * k for ch, b in box.items()}

    def path(ch, left):
        pen = SVGPathPen(gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        gs[cmap[ord(ch)]].draw(TransformPen(pen, (k, 0, 0, -k, left - box[ch][0] * k, BASE)))
        return f'<path fill="{WHITE}" d="{pen.getCommands()}"/>'

    left = 50 - (width["S"] + GAP_S + HEART_W + GAP_A + width["A"]) / 2
    mid = left + width["S"] + GAP_S + HEART_W / 2
    heart = (f'<path fill="{PINK}" transform="translate({mid:.2f} {HEART_Y}) scale({HEART_SCALE}) translate(-50 -50.7)" d="{HEART}"/>')
    return path("S", left) + heart + path("A", mid + HEART_W / 2 + GAP_A)


def main():
    body = f'<circle cx="50" cy="50" r="43" fill="none" stroke="{RING}" stroke-width="1.8"/>' + letters(TTFont(sys.argv[1]))
    mark = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="50" fill="{BLUE}"/>{body}</svg>'
    (ICONS / "mark.svg").write_text(mark, "utf-8")
    # 桌面图标:四周多留边,安卓 maskable 裁成圆也不会切到粉圈
    app = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -8 116 116"><rect x="-8" y="-8" width="116" height="116" fill="{BLUE}"/>{body}</svg>'
    for name, size, svg in (("icon-512", 512, app), ("icon-192", 192, app), ("apple-touch-icon", 180, app), ("favicon-32", 32, mark)):
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(ICONS / f"{name}.png"), output_width=size, output_height=size)


if __name__ == "__main__":
    main()
