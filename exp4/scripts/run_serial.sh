#!/usr/bin/env bash
# 串行（单机）Apriori：生成事务表 + 逐层挖掘
# 用法: ./scripts/run_serial.sh [minSup=8] [maxLen=3]
set -euo pipefail
cd "$(dirname "$0")/.."

MIN_SUP="${1:-8}"
MAX_LEN="${2:-3}"

python3 scripts/build_transactions.py
python3 src/apriori_serial.py \
  --input data/transactions.tsv \
  --min-sup "$MIN_SUP" --max-len "$MAX_LEN" \
  --output results/apriori_serial.txt
