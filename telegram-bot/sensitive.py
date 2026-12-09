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
    "中美", "中俄", "中法", "中德", "中欧关系", "中欧峰会",  # 合称不自动换国旗,标出来人工改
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


# ── 国名 → 国旗 emoji ─────────────────────────────────────────
# 发到小程序的文字(简报、将来的行程)里,国名一律换成国旗:更短,也避开国名这类敏感字眼。
# 只换完整国名和少数无歧义的合称;「中欧」(也指中欧地区)、单字简称(「法」=法律)这类故意不换。
FLAGS = {
    "🇨🇳": ["中华人民共和国", "中国", "China", "Chine"],
    "🇺🇸": ["美利坚合众国", "美国", "États-Unis", "Etats-Unis", "United States", "USA"],
    "🇫🇷": ["法国", "France"],
    "🇩🇪": ["德国", "Allemagne", "Germany"],
    "🇮🇹": ["意大利", "Italie", "Italy"],
    "🇪🇸": ["西班牙", "Espagne", "Spain"],
    "🇵🇱": ["波兰", "Pologne", "Poland"],
    "🇬🇧": ["英国", "Royaume-Uni", "United Kingdom"],
    "🇺🇦": ["乌克兰", "Ukraine"],
    "🇷🇺": ["俄罗斯", "俄国", "Russie", "Russia"],
    "🇯🇵": ["日本", "Japon", "Japan"],
    "🇰🇷": ["韩国", "Corée du Sud", "South Korea"],
    "🇮🇳": ["印度", "Inde", "India"],
    "🇮🇩": ["印度尼西亚", "印尼", "Indonésie", "Indonesia"],
    "🇨🇦": ["加拿大", "Canada"],
    "🇦🇺": ["澳大利亚", "澳洲", "Australie", "Australia"],
    "🇧🇷": ["巴西", "Brésil", "Brazil"],
    "🇹🇷": ["土耳其", "Turquie", "Turkey", "Türkiye"],
    "🇧🇪": ["比利时", "Belgique", "Belgium"],
    "🇳🇱": ["荷兰", "Pays-Bas", "Netherlands"],
    "🇨🇭": ["瑞士", "Suisse", "Switzerland"],
    "🇦🇹": ["奥地利", "Autriche", "Austria"],
    "🇸🇪": ["瑞典", "Suède", "Sweden"],
    "🇩🇰": ["丹麦", "Danemark", "Denmark"],
    "🇫🇮": ["芬兰", "Finlande", "Finland"],
    "🇵🇹": ["葡萄牙", "Portugal"],
    "🇬🇷": ["希腊", "Grèce", "Greece"],
    "🇮🇪": ["爱尔兰", "Irlande", "Ireland"],
    "🇨🇿": ["捷克", "Tchéquie", "Czechia"],
    "🇭🇺": ["匈牙利", "Hongrie", "Hungary"],
    "🇷🇴": ["罗马尼亚", "Roumanie", "Romania"],
    "🇱🇺": ["卢森堡", "Luxembourg"],
    "🇳🇴": ["挪威", "Norvège", "Norway"],
    "🇮🇱": ["以色列", "Israël", "Israel"],
    "🇲🇦": ["摩洛哥", "Maroc", "Morocco"],
    "🇩🇿": ["阿尔及利亚", "Algérie", "Algeria"],
    "🇸🇦": ["沙特阿拉伯", "沙特", "Arabie saoudite", "Saudi Arabia"],
    "🇦🇪": ["阿联酋", "Émirats arabes unis", "UAE"],
    "🇲🇽": ["墨西哥", "Mexique", "Mexico"],
    "🇪🇺": ["欧盟", "Union européenne", "European Union"],
}
# 「中美」「中法」这类两国合称故意不换:「美中不足」「集中德国」「中英文」会被误伤
_NAME2FLAG = {n: f for f, names in FLAGS.items() for n in names}
# 媒体/公司名里的国名不换:France Inter 不能变成「🇫🇷 Inter」
_KEEP = re.compile(r"(?:Air|Radio|Gaz de|Business) France|France ?(?:Inter|Info|Culture|Bleu|Télévisions|"
                   r"Travail|Stratégie|Médias|Presse|Galop|\d)|franceinfo|Europe 1|Canada Dry", re.I)


def _pattern(name):
    # 拉丁字母的名字要整词匹配(France ≠ Francesca);中文直接子串匹配
    return rf"(?<![\w-]){re.escape(name)}(?![\w-])" if re.match(r"[A-Za-zÀ-ÿ]", name) else re.escape(name)


_FLAG_RX = re.compile("|".join(_pattern(n) for n in sorted(_NAME2FLAG, key=len, reverse=True)))
_FOLD = {n.lower(): f for n, f in _NAME2FLAG.items()}


def flagify(text):
    """把文字里的国名换成国旗 emoji(「中国电动车」→「🇨🇳电动车」,「France」→「🇫🇷」)。"""
    text = text or ""
    keep = [m.span() for m in _KEEP.finditer(text)]

    def sub(m):
        if any(a <= m.start() < b for a, b in keep):
            return m.group(0)
        return _NAME2FLAG.get(m.group(0)) or _FOLD.get(m.group(0).lower(), m.group(0))
    return _FLAG_RX.sub(sub, text)
