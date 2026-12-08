#!/usr/bin/env python3
"""逐行比对串行与 Spark 的频繁项集输出，验证结果完全一致。

用法: python3 scripts/compare.py [serial.txt] [spark.txt]
"""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(path):
    d = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        sup, items = line.split("\t")
        d[items] = int(sup)
    return d


def main():
    a = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/apriori_serial.txt"
    b = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "results/apriori_spark.txt"
    da, db = load(a), load(b)

    lv = Counter(len(k.split(",")) for k in da)
    lv2 = Counter(len(k.split(",")) for k in db)
    print(f"串行: {len(da)} 个频繁项集 " + " ".join(f"L{k}={lv[k]}" for k in sorted(lv)))
    print(f"Spark: {len(db)} 个频繁项集 " + " ".join(f"L{k}={lv2[k]}" for k in sorted(lv2)))

    only_a = set(da) - set(db)
    only_b = set(db) - set(da)
    diff = {k: (da[k], db[k]) for k in set(da) & set(db) if da[k] != db[k]}
    print(f"仅串行有: {len(only_a)}   仅 Spark 有: {len(only_b)}   支持度不同: {len(diff)}")

    same_bytes = a.read_bytes() == b.read_bytes()
    print("逐字节相同:", "是" if same_bytes else "否")
    if not same_bytes and not (only_a or only_b or diff):
        print("（项集与支持度一致，仅行序不同）")
    sys.exit(0 if same_bytes else 1)


if __name__ == "__main__":
    main()
