"""同人同日的两条行程是否其实是同一件事——共享给入库、去重、同步脚本。

Playbook 每天跑两次、还会回看几天,headless claude 每次对同一句行程的措辞都不一样
(「Rencontre avec François Hollande à Bruxelles」/「François Hollande rencontre
Stéphane Séjourné dans la matinée」…),所以不能按标题原文去重,要按关键词重合度。
"""
import re
import unicodedata


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


_STOP = {"de", "la", "le", "les", "des", "du", "et", "a", "au", "en", "avec", "il", "s", "the", "of",
         "and", "in", "to", "mr", "ms", "sejourne", "stephane", "attal", "gabriel", "executive",
         "vice", "president", "commissaire", "europeen", "charge", "puis", "ensuite"}


def _words(s: str) -> set:
    return {w for w in _norm(s).split() if len(w) > 2 and w not in _STOP}


def similar(a: str, b: str) -> bool:
    """去掉停用词和两人名字后,较短那条的关键词有 ≥60% 出现在另一条里就算同一件事。"""
    if _norm(a) == _norm(b):
        return True
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return False
    return len(wa & wb) / min(len(wa), len(wb)) >= 0.6
