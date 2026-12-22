"""
生成网页图标(圆章:欧盟蓝 #003399 + 金圈 #FFCC00 + S&A,Libre Baskerville Bold)。改图标时才在本机跑,产物进 git。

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
BLUE, GOLD, WHITE = "#003399", "#FFCC00", "#FFFFFF"
WIDTH, GAP = 67, 1.6   # S&A 总宽、字距(画布 100×100)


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
        pen = SVGPathPen(gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        gs[cmap[ord(ch)]].draw(TransformPen(pen, (scale, 0, 0, -scale, x - x0 * scale, y)))
        out += f'<path fill="{GOLD if ch == "&" else WHITE}" d="{pen.getCommands()}"/>'
        x += (x1 - x0) * scale + GAP
    return out


def main():
    body = f'<circle cx="50" cy="50" r="43" fill="none" stroke="{GOLD}" stroke-width="1.8"/>' + letters(TTFont(sys.argv[1]))
    mark = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="50" fill="{BLUE}"/>{body}</svg>'
    (ICONS / "mark.svg").write_text(mark, "utf-8")
    # 桌面图标:四周多留边,安卓 maskable 裁成圆也不会切到金圈
    app = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -8 116 116"><rect x="-8" y="-8" width="116" height="116" fill="{BLUE}"/>{body}</svg>'
    for name, size, svg in (("icon-512", 512, app), ("icon-192", 192, app), ("apple-touch-icon", 180, app), ("favicon-32", 32, mark)):
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(ICONS / f"{name}.png"), output_width=size, output_height=size)


if __name__ == "__main__":
    main()
