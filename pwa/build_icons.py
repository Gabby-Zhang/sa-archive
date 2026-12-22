"""
生成网页图标(圆章:天蓝底 + 粉圈 + S♥A,Libre Baskerville Bold)。改图标时才在本机跑,产物进 git。

  pip install fonttools brotli cairosvg
  npm pack @fontsource/libre-baskerville   # 解压后取 files/libre-baskerville-latin-700-normal.woff2(OFL 授权)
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
WIDTH, GAP = 67, 1.6   # 字号按「S&A」总宽 67 定(画布 100×100),& 的位置放爱心
# A 上窄下宽,按外沿居中会显得右边空:A 往爱心靠 4.5,两边的平均间距才相等;整体再右移一半回到正中
A_SHIFT, ALL_SHIFT = -4.5, 2.25
HEART = ('<path fill="%s" transform="translate(46 50) scale(.74) translate(-50 -50.7)" '
         'd="M50 63C38 54 36.5 48.5 36.5 45.3a6.9 6.9 0 0 1 13.5-2 6.9 6.9 0 0 1 13.5 2C63.5 48.5 62 54 50 63Z"/>' % PINK)


def letters(font):
    gs, cmap = font.getGlyphSet(), font.getBestCmap()
    boxes = []
    for ch in "S&A":
        bp = BoundsPen(gs)
        gs[cmap[ord(ch)]].draw(bp)
        boxes.append((ch, bp.bounds))
    scale = (WIDTH - 2 * GAP) / sum(b[2] - b[0] for _, b in boxes)
    cap = boxes[2][1][3]                     # 按 A 的高度垂直居中
    x, y, out = 50 - WIDTH / 2, 50 + cap * scale / 2, ""
    for ch, (x0, _, x1, _) in boxes:
        if ch == "&":
            out += HEART
            x += (x1 - x0) * scale + GAP
            continue
        dx = A_SHIFT if ch == "A" else 0
        pen = SVGPathPen(gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        gs[cmap[ord(ch)]].draw(TransformPen(pen, (scale, 0, 0, -scale, x + dx - x0 * scale, y)))
        out += f'<path fill="{WHITE}" d="{pen.getCommands()}"/>'
        x += (x1 - x0) * scale + GAP
    return f'<g transform="translate({ALL_SHIFT} 0)">{out}</g>'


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
