#!/usr/bin/env bash
# Spark 并行 Apriori
# 用法:
#   ./scripts/run_spark.sh local [minSup] [maxLen]   # 本机 local[4]（默认，稳定）
#   ./scripts/run_spark.sh yarn  [minSup] [maxLen]   # 伪分布式：HDFS + YARN（可选）
#
# 注：WSL 的回环端口转发不稳定，YARN 模式的 shuffle 拉取偶发 FetchFailed，
#     重跑有较大概率成功；local 模式不受影响。
set -euo pipefail
cd "$(dirname "$0")/.."

MODE="${1:-local}"
MIN_SUP="${2:-8}"
MAX_LEN="${3:-3}"

export JAVA_HOME=/home/gray/java11
export HADOOP_HOME=/home/gray/hadoop-3.3.6
export HADOOP_CONF_DIR="$HADOOP_HOME/etc/hadoop"
export YARN_CONF_DIR="$HADOOP_CONF_DIR"
export SPARK_HOME=/home/gray/spark-3.5.9-bin-hadoop3
export SPARK_LOCAL_IP=10.255.255.254   # WSL: lo 上的 10.255.255.254，避开回环端口问题
export JAVA_TOOL_OPTIONS="-Djava.net.preferIPv4Stack=true"
export PATH="$JAVA_HOME/bin:$HADOOP_HOME/bin:$PATH"

[[ -f apriori-spark-1.0.jar ]] || bash build.sh

if [[ "$MODE" == "local" ]]; then
  rm -rf results/spark_raw
  "$SPARK_HOME/bin/spark-submit" --master 'local[4]' --driver-memory 2g \
    --conf spark.driver.host=10.255.255.254 \
    --conf spark.driver.bindAddress=10.255.255.254 \
    --class sdu.bigdata.AprioriSpark apriori-spark-1.0.jar \
    "file://$PWD/data/transactions.tsv" "file://$PWD/results/spark_raw" "$MIN_SUP" "$MAX_LEN"
  cat results/spark_raw/part-* > results/apriori_spark.txt
else
  # 伪分布式：事务表上传 HDFS，Spark on YARN 运行
  jps | grep -q NameNode || { echo "HDFS/YARN 未启动: bash ~/hadoop.sh start"; exit 1; }
  hdfs dfs -mkdir -p /input/exp4
  hdfs dfs -put -f data/transactions.tsv /input/exp4/transactions.tsv
  hdfs dfs -rm -r -f /output/exp4_apriori >/dev/null 2>&1 || true

  "$SPARK_HOME/bin/spark-submit" --master yarn --deploy-mode client \
    --driver-memory 2g --executor-memory 1g --executor-cores 1 --num-executors 2 \
    --conf spark.driver.host=10.255.255.254 \
    --conf spark.driver.bindAddress=10.255.255.254 \
    --conf spark.yarn.appMasterEnv.SPARK_LOCAL_IP=10.255.255.254 \
    --conf spark.executorEnv.SPARK_LOCAL_IP=10.255.255.254 \
    --conf spark.executorEnv.JAVA_TOOL_OPTIONS=-Djava.net.preferIPv4Stack=true \
    --class sdu.bigdata.AprioriSpark apriori-spark-1.0.jar \
    hdfs://localhost:19001/input/exp4/transactions.tsv \
    hdfs://localhost:19001/output/exp4_apriori "$MIN_SUP" "$MAX_LEN"

  hdfs dfs -cat /output/exp4_apriori/part-* > results/apriori_spark.txt
fi

echo ""
echo ">>> 结果前 10 行（results/apriori_spark.txt）:"
head -10 results/apriori_spark.txt
