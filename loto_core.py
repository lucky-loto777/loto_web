"""ロト分析コアロジック（Web用）"""
import csv as csv_mod
import math
import random
from collections import Counter, defaultdict
from itertools import combinations

COL_MAP = {
    "draw_no": ["回別","回号","抽選回","回数","開催回","no","draw_no","draw","第何回"],
    "date":    ["抽せん日","抽選日","date","日付"],
    "n1":  ["第1数字","第１数字","数字1","n1","num1","本数字1"],
    "n2":  ["第2数字","第２数字","数字2","n2","num2","本数字2"],
    "n3":  ["第3数字","第３数字","数字3","n3","num3","本数字3"],
    "n4":  ["第4数字","第４数字","数字4","n4","num4","本数字4"],
    "n5":  ["第5数字","第５数字","数字5","n5","num5","本数字5"],
    "n6":  ["第6数字","第６数字","数字6","n6","num6","本数字6"],
    "n7":  ["第7数字","第７数字","数字7","n7","num7","本数字7"],
    "bonus":  ["ボーナス数字","ボーナス","bonus","b1","bonus1","bonus数字1","BONUS数字"],
    "bonus2": ["第2ボーナス数字","ボーナス数字2","bonus2","b2","bonus数字2","BONUS数字2"],
}

def _detect_col(headers, key):
    for h in headers:
        hn = h.strip().lower().replace(" ","").replace("　","")
        for c in COL_MAP.get(key, [key]):
            cn = c.strip().lower().replace(" ","").replace("　","")
            if hn == cn or cn in hn:
                return h
    return None

def _safe_int(val):
    if val is None: return None
    s = str(val).strip().replace(",","").replace("　","")
    s = s.translate(str.maketrans("０１２３４５６７８９","0123456789"))
    try: return int(float(s))
    except: return None

def load_csv(filepath, loto_type):
    """CSVを読み込み、draw辞書のリストを返す"""
    required = [f"n{i}" for i in range(1, loto_type+1)]
    for enc in ["utf-8-sig","utf-8","shift_jis","cp932","euc_jp"]:
        try:
            with open(filepath, newline="", encoding=enc) as f:
                rows = list(csv_mod.reader(f))
            hdr_idx = next((i for i,r in enumerate(rows[:8]) if len([c for c in r if c.strip()])>=5), 0)
            headers = [c.strip() for c in rows[hdr_idx]]
            data = [r for r in rows[hdr_idx+1:] if any(c.strip() for c in r)]
            col_idx = {}
            for key in required + ["draw_no","date","bonus","bonus2"]:
                col_name = _detect_col(headers, key)
                if col_name is not None:
                    col_idx[key] = headers.index(col_name)
            missing = [k for k in required if k not in col_idx]
            if missing:
                raise ValueError(f"必須列不明: {missing}")
            draws = []
            for i, row in enumerate(data):
                row = list(row) + [None]*(len(headers)-len(row))
                try:
                    nums = [_safe_int(row[col_idx[k]]) for k in required]
                    if any(n is None or n < 1 for n in nums) or len(set(nums))!=len(nums):
                        continue
                    d = {"draw_no": _safe_int(row[col_idx["draw_no"]]) if "draw_no" in col_idx else i+1}
                    d["date"] = str(row[col_idx["date"]]).strip() if "date" in col_idx else ""
                    for k,n in zip(required,nums): d[k]=n
                    for key in ["bonus","bonus2"]:
                        if key in col_idx: d[key]=_safe_int(row[col_idx[key]])
                    draws.append(d)
                except: continue
            if draws:
                return draws
        except (UnicodeDecodeError, LookupError):
            continue
    raise ValueError("CSVを読み込めませんでした")

def main_nums(draw, lt):
    return [draw[f"n{i}"] for i in range(1, lt+1)]

def analyze_frequency(draws, lt):
    c = Counter()
    for d in draws:
        for n in main_nums(d, lt): c[n] += 1
    return c

def analyze_interval(draws, lt):
    max_n = 43 if lt==6 else 37
    last = {}; ivs = defaultdict(list)
    for i, d in enumerate(draws):
        for n in main_nums(d, lt):
            if n in last: ivs[n].append(i - last[n])
            last[n] = i
    total = len(draws); res = {}
    for n in range(1, max_n+1):
        avg = sum(ivs[n])/len(ivs[n]) if ivs[n] else 0
        since = total - last.get(n, 0)
        res[n] = {"avg_interval": avg, "since_last": since,
                  "overdue": since > avg*1.5 if avg > 0 else False}
    return res

def analyze_pairs(draws, lt, top_n=50):
    c = Counter()
    for d in draws:
        for pair in combinations(sorted(main_nums(d, lt)), 2): c[pair] += 1
    return c.most_common(top_n)

def analyze_sum_range(draws, lt):
    sums = [sum(main_nums(d, lt)) for d in draws]
    avg = sum(sums)/len(sums)
    std = math.sqrt(sum((s-avg)**2 for s in sums)/len(sums))
    return {"avg": avg, "std": std}

def analyze_odd_even(draws, lt):
    c = Counter()
    for d in draws:
        odd = sum(1 for n in main_nums(d, lt) if n%2==1)
        c[f"{odd}奇{lt-odd}偶"] += 1
    return c.most_common()

def mc_score(cand, freq, interval, pairs, sum_stat, lt):
    total = sum(freq.values())//lt or 1
    pd = {p: c for p,c in pairs}
    fs = sum(freq.get(n,0) for n in cand)/len(cand)/total*100
    ivs = 0
    for n in cand:
        d = interval.get(n, {})
        if d.get("overdue"): ivs += 15
        elif d.get("avg_interval",0) > 0: ivs += min(d["since_last"]/d["avg_interval"]*8, 12)
    ivs /= len(cand)
    ps = sum(pd.get(p,0) for p in combinations(sorted(cand),2))
    mps = sum(c for _,c in pairs[:15]) or 1
    pair_s = ps/mps*30
    z = abs(sum(cand)-sum_stat["avg"])/(sum_stat["std"]+1e-9)
    sum_s = max(0, 15-z*3)
    return round(fs*0.30+ivs*0.25+pair_s*0.25+sum_s*0.20, 4)

def monte_carlo(draws, lt, n_sim=30000, top_k=5):
    freq = analyze_frequency(draws, lt)
    interval = analyze_interval(draws, lt)
    pairs = analyze_pairs(draws, lt)
    sum_stat = analyze_sum_range(draws, lt)
    max_n = 43 if lt==6 else 37
    nums = list(range(1, max_n+1))
    wts = [freq.get(n,1) for n in nums]
    scored = {}; seen = set()
    for _ in range(n_sim):
        pool = list(nums); w = list(wts); samp = []
        for _ in range(lt):
            tw = sum(w); r = random.random()*tw; cum = 0
            for idx, wi in enumerate(w):
                cum += wi
                if r <= cum:
                    samp.append(pool[idx]); pool.pop(idx); w.pop(idx); break
        key = tuple(sorted(samp))
        if key in seen: continue
        seen.add(key)
        scored[key] = mc_score(list(key), freq, interval, pairs, sum_stat, lt)
    top = sorted(scored.items(), key=lambda x:-x[1])[:top_k]
    return top, freq, interval, pairs, sum_stat

def run_analysis(filepath, loto_type, n_sim=30000, top_k=5):
    draws = load_csv(filepath, loto_type)
    top, freq, interval, pairs, sum_stat = monte_carlo(draws, loto_type, n_sim, top_k)
    max_n = 43 if loto_type==6 else 37
    last = draws[-1]
    last_nums = set(main_nums(last, loto_type))

    freq_list = [{"n": n, "count": c, "pct": round(c/len(draws)*100, 1)}
                 for n, c in freq.most_common()]

    overdue = sorted(
        [{"n": n, "since": d["since_last"], "avg": round(d["avg_interval"],1),
          "ratio": round(d["since_last"]/d["avg_interval"],1) if d["avg_interval"]>0 else 0}
         for n, d in interval.items() if d["overdue"]],
        key=lambda x: -x["since"]
    )

    top_pairs = [{"pair": list(p), "count": c} for p,c in pairs[:10]]

    odd_even = analyze_odd_even(draws, loto_type)

    recs = []
    for rank, (nums_tuple, score) in enumerate(top):
        nums_list = sorted(nums_tuple)
        od = [n for n in nums_list if interval.get(n,{}).get("overdue")]
        overlap = sorted(set(nums_list) & last_nums)
        recs.append({
            "rank": rank+1,
            "nums": nums_list,
            "score": score,
            "total": sum(nums_list),
            "odd": sum(1 for n in nums_list if n%2==1),
            "even": sum(1 for n in nums_list if n%2==0),
            "overdue": od,
            "overlap": overlap,
        })

    return {
        "draws_count": len(draws),
        "latest": {
            "no": last.get("draw_no","?"),
            "date": last.get("date",""),
            "nums": sorted(last_nums),
        },
        "freq": freq_list,
        "overdue": overdue[:8],
        "pairs": top_pairs,
        "odd_even": [{"pat": p, "count": c} for p,c in odd_even[:5]],
        "sum_avg": round(sum_stat["avg"],1),
        "sum_std": round(sum_stat["std"],1),
        "recommendations": recs,
        "max_n": max_n,
    }
