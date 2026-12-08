#!/usr/bin/env python3
"""从频繁项集结果生成关联规则（用于报告展示）。

用法: python3 scripts/top_rules.py results/apriori_serial.txt 119 [--top 15]
"""
import argparse
import itertools
from collections import Counter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("itemsets")
    ap.add_argument("n_docs", type=int)
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--min-conf", type=float, default=0.5)
    ap.add_argument("--min-lift", type=float, default=1.5)
    args = ap.parse_args()

    sup = {}
    for line in open(args.itemsets):
        s, items = line.rstrip("\n").split("\t")
        sup[frozenset(items.split(","))] = int(s)

    rules = []
    for itemset, s in sup.items():
        if len(itemset) < 2:
            continue
        for r in range(1, len(itemset)):
            for body in itertools.combinations(sorted(itemset), r):
                body = frozenset(body)
                head = itemset - body
                conf = s / sup[body]
                lift = conf * args.n_docs / sup[head]
                if conf >= args.min_conf and lift >= args.min_lift:
                    rules.append((lift, conf, s, tuple(sorted(body)), tuple(sorted(head))))

    rules.sort(key=lambda x: (-x[0], -x[1]))
    print(f"规则数={len(rules)}（min_conf={args.min_conf}, min_lift={args.min_lift}）")
    print(f"{'支持度':>4}  {'置信度':>6}  {'提升度':>6}  规则")
    for lift, conf, s, body, head in rules[:args.top]:
        print(f"{s:>6}  {conf:>7.3f}  {lift:>7.2f}  {' + '.join(body)} -> {' + '.join(head)}")


if __name__ == "__main__":
    main()
