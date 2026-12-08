#!/usr/bin/env python3
"""把 data/posts/*.txt 转成事务表：一行一篇博文，items = 去停词后的唯一单词。

输出 data/transactions.tsv：post_id \t word1,word2,...（字典序）
"""
import argparse
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)*")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-len", type=int, default=3)
    ap.add_argument("--out", default=str(ROOT / "data/transactions.tsv"))
    args = ap.parse_args()

    stop = set()
    for line in (ROOT / "data/stopwords_en.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip().lower()
        if line and not line.startswith("#"):
            stop.add(line)

    rows, df = [], Counter()
    for path in sorted((ROOT / "data/posts").glob("*.txt")):
        text = path.read_text(encoding="utf-8").lower().replace("\u2019", "'")
        items = {w for w in TOKEN.findall(text)
                 if len(w) >= args.min_len and w not in stop and not w.endswith("'s")}
        if not items:
            continue
        rows.append((path.stem, sorted(items)))
        df.update(items)

    with open(args.out, "w", encoding="utf-8") as fh:
        for pid, items in rows:
            fh.write(pid + "\t" + ",".join(items) + "\n")

    sizes = [len(items) for _, items in rows]
    print(f"文档数={len(rows)}  词表={len(df)}  "
          f"平均事务长度={sum(sizes) / len(sizes):.1f}  最大={max(sizes)}")
    for s in (5, 8, 10, 15, 20):
        print(f"  支持度>={s} 的单词数: {sum(1 for v in df.values() if v >= s)}")
    print("Top20 高频词:", ", ".join(f"{w}({n})" for w, n in df.most_common(20)))
    print(f"输出 -> {args.out}")


if __name__ == "__main__":
    main()
