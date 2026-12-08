#!/usr/bin/env python3
"""单机串行 Apriori：逐层生成候选项集，扫描事务统计支持度。

用法: python3 src/apriori_serial.py --input data/transactions.tsv --min-sup 8 \
          --max-len 3 --output results/apriori_serial.txt
"""
import argparse
import itertools
import time
from collections import Counter


def load(path):
    txs = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            _, items = line.rstrip("\n").split("\t")
            txs.append(tuple(items.split(",")))
    return txs


def apriori_gen(prev, k):
    """F_{k-1} 自连接 + 子集剪枝，返回候选 k-项集列表。"""
    prev = sorted(prev)
    prev_set = set(prev)
    cands = []
    for i, a in enumerate(prev):
        for b in prev[i + 1:]:
            if a[:-1] != b[:-1]:
                break
            cand = a + (b[-1],)
            if all(tuple(cand[:j]) + tuple(cand[j + 1:]) in prev_set for j in range(k)):
                cands.append(cand)
    return cands


def count_support(txs, cands, k, vocab):
    """水平计数：每条事务生成其 k-子集，命中候选集则计数。"""
    cand_set = set(cands)
    counts = Counter()
    for tx in txs:
        items = [w for w in tx if w in vocab]
        if len(items) < k:
            continue
        for comb in itertools.combinations(items, k):
            if comb in cand_set:
                counts[comb] += 1
    return counts


def mine(txs, min_sup, max_len):
    vocab = {w for tx in txs for w in tx}
    singleton = Counter(w for tx in txs for w in set(tx))
    freq = {(w,): n for w, n in singleton.items() if n >= min_sup}
    levels = [freq]
    stats = [(1, len(vocab), len(freq))]
    vocab = {w for (w,) in freq}
    for k in range(2, max_len + 1):
        cands = apriori_gen(list(freq), k)
        if not cands:
            break
        counts = count_support(txs, cands, k, vocab)
        freq = {c: n for c, n in counts.items() if n >= min_sup}
        if not freq:
            break
        levels.append(freq)
        stats.append((k, len(cands), len(freq)))
    return levels, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/transactions.tsv")
    ap.add_argument("--min-sup", type=int, default=8, help="绝对支持度（文档数）")
    ap.add_argument("--max-len", type=int, default=3)
    ap.add_argument("--output", default="results/apriori_serial.txt")
    args = ap.parse_args()

    txs = load(args.input)
    t0 = time.time()
    levels, stats = mine(txs, args.min_sup, args.max_len)
    elapsed = time.time() - t0

    lines = []
    for k, lv in enumerate(levels, start=1):
        for itemset, n in lv.items():
            lines.append(f"{n}\t{','.join(itemset)}")
    lines.sort(key=lambda s: (s.count(","), -int(s.split("\t")[0]), s))
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    print(f"文档={len(txs)}  min_sup={args.min_sup}  最大项集长度={args.max_len}")
    print("各层候选/频繁项集数:", ", ".join(f"L{k}: {c}->{f}" for k, c, f in stats))
    print(f"耗时 {elapsed:.2f} s -> {args.output}")

    top = sorted(((n, itemset) for lv in levels for itemset, n in lv.items() if len(itemset) > 1),
                 key=lambda x: (-x[0], x[1]))[:10]
    print("支持度最高的 10 个多项集:")
    for n, itemset in top:
        print(f"  {n:3d}  {' + '.join(itemset)}")


if __name__ == "__main__":
    main()
