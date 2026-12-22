"""照片标签:images.album 一列里存多个标签,用空格隔开(如 "dump volta"),photo.py 写、pwa/build_data.py 读。
统一小写,免得 #Volta 和 #volta 变成两个。SS / GA / 两人 不算标签,归到 person。
pwa/site/admin.js 的 cleanTags 是同一套规则,改这里要同步。"""
import re

SS, GA = "Stéphane Séjourné", "Gabriel Attal"
_WHO = {"ss": SS, "塞若内": SS, "séjourné": SS, "sejourne": SS,
        "ga": GA, "老塔": GA, "阿塔尔": GA, "attal": GA,
        "sa": "S&A", "s&a": "S&A", "两人": "S&A", "同框": "S&A"}
_OLD = {"ss_june_dump": ["ss", "dump"]}      # 一张照片只能挂一个标签时起的合集名
_SEP = re.compile(r"[\s#＃,，、;；]+")


def split_tags(text):
    """"SS #Dump volta" → ("Stéphane Séjourné", ["dump", "volta"]);没提到人物时第一项是 ""。"""
    people, tags = set(), []
    for word in filter(None, _SEP.split((text or "").lower())):
        for t in _OLD.get(word, [word]):
            if t in _WHO:
                people.add(_WHO[t])
            elif t not in tags:
                tags.append(t)
    return ("S&A" if len(people) > 1 else people.pop() if people else ""), tags
