"""生成手机网页「塞若内行程汇总」的底图 pwa/site/map.json(进 git;只有想换取景/精细度时才需要重跑)。

底图来自 Natural Earth(公有领域),经 npm 包 world-atlas:
    npm pack world-atlas@2 && tar xf world-atlas-2*.tgz
    python3 pwa/build_map.py package/
投影是墨卡托,x = 经度、y = 墨卡托纬度(都以「度」计)× scale;missions.js 里的 proj() 必须用同一公式。
"""
import json
import math
import pathlib
import sys

OUT = pathlib.Path(__file__).resolve().parent / "site" / "map.json"
# 名字: (文件, 西, 东, 南, 北, 每度多少单位)。欧洲竖屏取景;全球只取去过的范围(北美东部 ~ 日本、阿根廷 ~ 北欧)
VIEWS = {
    "europe": ("countries-50m.json", -12, 37, 34, 69.5, 10),
    "world": ("countries-110m.json", -100, 150, -43, 71, 2),
}


def merc(lat):
    lat = max(-85, min(85, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def clip(poly, box):
    """Sutherland–Hodgman:把多边形裁到矩形里。"""
    for axis, edge, sign in ((0, box[0], 1), (0, box[1], -1), (1, box[2], 1), (1, box[3], -1)):
        out = []
        for i, cur in enumerate(poly):
            prev = poly[i - 1]
            a, b = sign * (prev[axis] - edge), sign * (cur[axis] - edge)
            if (a >= 0) != (b >= 0):
                r = a / (a - b)
                out.append((prev[0] + r * (cur[0] - prev[0]), prev[1] + r * (cur[1] - prev[1])))
            if b >= 0:
                out.append(cur)
        poly = out
    return poly


def build(src, west, east, south, north, k):
    topo = json.loads(src.read_text("utf-8"))
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    top = merc(north)
    w, h = (east - west) * k, (top - merc(south)) * k
    pad = 6     # 画面外多留一点,裁切边不会露出来
    paths = {"land": [], "FR": [], "BE": []}
    for g in topo["objects"]["countries"]["geometries"]:
        polys = {"Polygon": [g.get("arcs")], "MultiPolygon": g.get("arcs")}.get(g["type"], [])
        for ring in (r for p in polys for r in p):
            pts = []
            for i in ring:
                seg = arcs[i] if i >= 0 else arcs[~i][::-1]
                pts += seg[1:] if pts else seg
            # 跨 180° 经线的国家(俄罗斯、斐济)把经度接连续,不然会拉出横贯全图的线
            for j in range(1, len(pts)):
                turn = round((pts[j - 1][0] - pts[j][0]) / 360)
                pts[j] = (pts[j][0] + 360 * turn, pts[j][1])
            pts = [((lon - west) * k, (top - merc(lat)) * k) for lon, lat in pts]
            pts = clip(pts, (-pad, w + pad, -pad, h + pad))
            out = []
            for x, y in pts:
                p = (round(x, 1), round(y, 1))
                if not out or abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= 0.8:
                    out.append(p)
            if len(out) >= 3:
                key = {"France": "FR", "Belgium": "BE"}.get(g["properties"]["name"], "land")
                paths[key].append("M" + "L".join(f"{x:g} {y:g}" for x, y in out) + "Z")
    return {"w": round(w, 1), "h": round(h, 1), "west": west, "top": round(top, 4), "k": k,
            "paths": {n: "".join(p) for n, p in paths.items()}}


if __name__ == "__main__":
    src = pathlib.Path(sys.argv[1])
    data = {name: build(src / f, *rest) for name, (f, *rest) in VIEWS.items()}
    OUT.write_text(json.dumps(data, separators=(",", ":")), "utf-8")
    print(f"✅ {OUT} {OUT.stat().st_size // 1024} KB", {n: (v["w"], v["h"]) for n, v in data.items()})
