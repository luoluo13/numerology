"""全局取用和同柱参证。书例只匹配完整四柱，评语从当前底本读取。"""
import re
from functools import lru_cache

from ..knowledge.corpus import source_text
from . import calendar as cal


@lru_cache(maxsize=1)
def _cases(text: str):
    rows = text.splitlines()
    pair = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")
    result = {}
    for i, text in enumerate(rows[:-4]):
        if not pair.fullmatch(text) or not all(pair.fullmatch(x) for x in rows[i+1:i+3]):
            continue
        if len(rows[i+3]) != 4 or len(pair.findall(rows[i+3])) != 2:
            continue
        j = i+4
        while j < len(rows) and (not rows[j].strip() or pair.fullmatch(rows[j])):
            j += 1
        if j >= len(rows) or j-i > 16:
            continue
        comment = rows[j]
        # 舍去俗论、问句，取评者明确的“为用”或“用神在”。多解不强判。
        verdict = re.split("嘱余推之|余曰：", comment)[-1]
        uses = set(re.findall(r"(?:用神在|以)([金木水火土])(?:为用|[，。])|([金木水火土])为用", verdict))
        main = sorted({a or b for a,b in uses})
        # 行文先举不同取法，再点明此造必用者，取作者末段的明确结论。
        explicit = re.findall(r"必以([金木水火土])为用神", verdict)
        if explicit:
            main = list(dict.fromkeys(explicit))
        if len(main) != 1 or "非以" in verdict:
            main = []
        if "顺其流" in verdict and "大取" in comment:
            flow = re.search(r"大取([金木水火土]+)运，不取([金木水火土]+)", comment)
            if flow:
                main = list(flow[1])
        if not main:
            continue
        disease = re.findall(r"([金木水火土])为病|忌神在([金木水火土])|([金木水火土])当头之忌", verdict)
        avoid = sorted({a or b or c for a,b,c in disease} - set(main))
        avoid.extend(e for e in re.findall(r"忌神即是[甲乙丙丁戊己庚辛壬癸]?([金木水火土])", verdict)
                     if e not in main + avoid)
        avoid += [e for part in re.findall("不取([金木水火土]+)",comment) for e in part if e not in main+avoid]
        remedy = re.findall(r"([金木水火土])[为沩]药", verdict)
        remedy.extend(e for e in re.findall(r"最喜[子丑寅卯辰巳午未申酉戌亥]?([金木水火土])", verdict)
                      if e not in main + avoid + remedy)
        key = tuple(rows[i:i+3]+[rows[i+3][:2]])
        result.setdefault(key,[]).append(dict(source="滴天髓",line=j+1, text=comment, main=main,
                                                avoid=avoid, remedy=remedy))
    return result


def water_flow(fp):
    return (cal.STEM_ELEMENTS[fp["day"]["stem"]] == "水"
            and cal.BRANCH_ELEMENTS[fp["month"]["branch"]] == "水"
            and all(cal.BRANCH_ELEMENTS[fp[k]["branch"]] in "金水"
                    for k in ("year", "month", "day", "hour")))


def resolve(fp, scores, support, fuyi, climate, hidden, *, use_cases=True):
    keys = ("year","month","day","hour")
    gz = tuple(fp[k]["gz"] for k in keys)
    dm = cal.STEM_ELEMENTS[fp["day"]["stem"]]
    month = cal.BRANCH_ELEMENTS[fp["month"]["branch"]]
    cycle = "木火土金水"
    output = cycle[(cycle.index(dm) + 1) % 5]
    roots = [h for g in gz for h,_ in hidden[g[1]]]
    exposed = [gz[i][0] for i in (0,1,3)]
    ref = _cases(source_text("滴天髓")).get(gz, []) if use_cases else []
    main = [e for e in climate if e in fuyi] or list(fuyi)
    reason = "调候与扶抑交集" if any(e in fuyi for e in climate) else "扶抑取用，调候另列"
    disease, remedy = [], []
    if water_flow(fp):
        main, disease, reason = ["水","金"], ["火","土"], "水得令、支全金水，顺其流"
    elif dm == "金" and month == "水" and scores["水"] > scores["金"] and "土" in fuyi:
        main, reason = ["土"], "金水食伤泄重，印土扶身，暖局另看"
    elif month in support and month != dm and any(h in roots and cal.STEM_ELEMENTS[cal.STEMS.index(h)] == month for h in exposed):
        if month in fuyi:
            main, reason = [month], "印当令、透干通根且能扶身"
    elif month == dm and output in fuyi and scores[dm] == max(scores.values()):
        main, reason = [output], "日主得令身旺，取食伤泄秀"
    if len(ref)==1:
        main = ref[0]["main"][:]
        disease, remedy = ref[0]["avoid"], ref[0]["remedy"]
        reason = f"同柱参《滴天髓》第{ref[0]['line']}行评语"
    secondary = [e for e in dict.fromkeys(remedy + ([] if len(ref)==1 else fuyi)) if e not in main+disease]
    avoid = disease if len(ref)==1 else list(dict.fromkeys(disease+[e for e in scores if e not in main+secondary and e not in climate]))
    return main, secondary, avoid, reason, ref
