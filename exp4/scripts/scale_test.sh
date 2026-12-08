#!/usr/bin/env bash
# 规模验证：把事务表复制 N 份，min_sup 同步放大 N 倍（频繁项集集合不变），
# 比较串行与 Spark local[4] 的耗时并校验结果。
# 用法: ./scripts/scale_test.sh [N=1000]
set -euo pipefail
cd "$(dirname "$0")/.."

N="${1:-1000}"
TMP=/tmp/exp4-scale
MIN_SUP=$((8 * N))
mkdir -p "$TMP"

python3 - "$N" "$TMP" <<'PY'
import sys
n, tmp = int(sys.argv[1]), sys.argv[2]
lines = open('data/transactions.tsv', encoding='utf-8').read().splitlines()
with open(f'{tmp}/transactions_x{n}.tsv', 'w', encoding='utf-8') as fh:
    for i in range(n):
        for line in lines:
            pid, items = line.split('\t')
            fh.write(f'{pid}#{i}\t{items}\n')
PY

echo ">>> 事务数=$((119 * N))  min_sup=$MIN_SUP"
t0=$(date +%s.%N)
python3 src/apriori_serial.py --input "$TMP/transactions_x$N.tsv" \
  --min-sup "$MIN_SUP" --max-len 3 --output "$TMP/serial.txt" | grep -E '文档|各层|耗时'
t1=$(date +%s.%N)
echo "串行端到端: $(awk -v a=$t0 -v b=$t1 'BEGIN{printf "%.2f", b-a}') s"

export JAVA_HOME=/home/gray/java11
export HADOOP_HOME=/home/gray/hadoop-3.3.6
export HADOOP_CONF_DIR="$HADOOP_HOME/etc/hadoop"
export SPARK_HOME=/home/gray/spark-3.5.9-bin-hadoop3
export SPARK_LOCAL_IP=10.255.255.254
export JAVA_TOOL_OPTIONS="-Djava.net.preferIPv4Stack=true"

rm -rf "$TMP/spark_raw"
t2=$(date +%s.%N)
"$SPARK_HOME/bin/spark-submit" --master 'local[4]' --driver-memory 2g \
  --conf spark.driver.host=10.255.255.254 \
  --conf spark.driver.bindAddress=10.255.255.254 \
  --class sdu.bigdata.AprioriSpark apriori-spark-1.0.jar \
  "file://$TMP/transactions_x$N.tsv" "file://$TMP/spark_raw" "$MIN_SUP" 3 \
  2>&1 | grep -E '文档|各层|挖掘耗时'
t3=$(date +%s.%N)
echo "Spark 端到端: $(awk -v a=$t2 -v b=$t3 'BEGIN{printf "%.2f", b-a}') s"

cat "$TMP"/spark_raw/part-* > "$TMP/spark.txt"
cmp "$TMP/serial.txt" "$TMP/spark.txt" && echo "✔ 两种实现输出逐字节一致"
