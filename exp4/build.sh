#!/usr/bin/env bash
# 编译 Spark 版 Apriori：javac + Hadoop/Spark classpath（无需 Maven）
# 用法: bash build.sh    产物: apriori-spark-1.0.jar
set -euo pipefail
cd "$(dirname "$0")"

export JAVA_HOME=/home/gray/java11
export HADOOP_HOME=/home/gray/hadoop-3.3.6
export SPARK_HOME=/home/gray/spark-3.5.9-bin-hadoop3

CP="$("$HADOOP_HOME/bin/hadoop" classpath):$SPARK_HOME/jars/*"
mkdir -p classes
find src/main/java -name '*.java' | xargs "$JAVA_HOME/bin/javac" -encoding UTF-8 -cp "$CP" -d classes
"$JAVA_HOME/bin/jar" cf apriori-spark-1.0.jar -C classes .
echo "✔ 编译完成: $(pwd)/apriori-spark-1.0.jar"
