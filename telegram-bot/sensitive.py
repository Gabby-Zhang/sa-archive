"""
小程序发布前的敏感词表(涉华话题等)。

每日简报草稿发给管理员审核时,用它在草稿顶部标出命中的词,方便先看这几处;
将来小程序同步任务也用它:行程等自动发布的内容命中了就转人工审核。
要加词直接往 WORDS 里加,大小写不敏感。
"""
import re

WORDS = [
    "中国", "中方", "北京", "习近平", "台湾", "香港", "新疆", "西藏",
    "China", "Chine", "Chinese", "chinois", "Beijing", "Pékin", "Taïwan", "Taiwan",
    "比亚迪", "BYD", "宁德", "CATL", "华为", "Huawei", "TikTok",
    "关税", "反补贴", "反倾销", "去风险", "de-risking", "derisking",
]

_RX = re.compile("|".join(re.escape(w) for w in sorted(WORDS, key=len, reverse=True)), re.I)


def hits(text):
    """返回 text 里命中的敏感词(去重、保持出现顺序)。"""
    seen = []
    for m in _RX.finditer(text or ""):
        w = m.group(0)
        if w.lower() not in [s.lower() for s in seen]:
            seen.append(w)
    return seen
