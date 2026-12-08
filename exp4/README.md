# 实验四 并行化数据挖掘算法设计（xkcd 博客频繁项集挖掘）

在独立目录中完成实验四：用 **Apriori** 在 xkcd 博客上挖掘频繁词集，分别实现单机串行版与 Spark 并行版，
两种实现的输出逐字节一致。

- 数据：blog.xkcd.com，119 篇博文（2006-10-06 ~ 2022-01-31，52,686 词）
- 事务：一篇博文 = 一条事务，项 = 去停词后长度 ≥3 的唯一单词（共 6,174 个词）
- 参数：`minSup = 8`（文档数的 6.7%），最大项集长度 3
- 结果：770 个频繁项集（L1=241、L2=388、L3=141），355 条关联规则（conf≥0.5、lift≥1.5）

## 目录结构

```
exp4/
├── data/
│   ├── posts/                 # 119 篇博文纯文本（抓取结果）
│   ├── html/                  # 索引页 HTML 缓存（可删，抓取时自动重建）
│   ├── stopwords_en.txt       # 停词表（stopwords-iso + 课程停词表 + 博客口语补充）
│   └── transactions.tsv       # 事务表：post_id \t w1,w2,...
├── scripts/
│   ├── crawl_xkcd_blog.py     # 抓取 14 个索引页 → 每篇博文一个 txt（限速 + 缓存）
│   ├── build_transactions.py  # 分词/去停词 → transactions.tsv
│   ├── run_serial.sh          # 串行实现
│   ├── run_spark.sh           # Spark 实现（yarn 伪分布式 / local）
│   ├── compare.py             # 逐行比对两种实现
│   ├── top_rules.py           # 由频繁项集生成关联规则
│   ├── scale_test.sh          # 规模验证：事务表复制 N 份后比较耗时与结果
│   └── build_report_docx.py   # 报告 Markdown -> Word（宋体小四、1.25 倍行距）
├── src/
│   ├── apriori_serial.py      # 单机 Python Apriori
│   └── main/java/sdu/bigdata/AprioriSpark.java  # Spark Java Apriori
├── results/                   # 两套输出（apriori_serial.txt / apriori_spark.txt）
├── build.sh                   # 编译 Spark 作业
├── 实验报告-实验四.md          # 报告源文件
└── 实验报告-实验四.docx        # 提交用 Word 版（直接填写课程模板，5 页）
```

## 快速开始

```bash
# 0. 需要 YARN 时先启动集群
bash ~/hadoop.sh start

# 1. 抓数据（data/posts 已有 119 篇，可跳过）
python3 scripts/crawl_xkcd_blog.py

# 2. 生成事务表
python3 scripts/build_transactions.py

# 3. 串行（单机）与 Spark 并行
./scripts/run_serial.sh                    # minSup=8 maxLen=3
bash build.sh
./scripts/run_spark.sh local               # 本机 local[4]（默认，稳定）
./scripts/run_spark.sh yarn                # 伪分布式：HDFS + YARN（可选）

# 4. 校验与规则
python3 scripts/compare.py
python3 scripts/top_rules.py results/apriori_serial.txt 119 --top 10

# 5. 规模验证（可选，约 1 分钟）
./scripts/scale_test.sh 1000

# 6. 重新生成 Word 报告（把内容填进 ../大数据实验报告模板.docx，需要 python-docx）
~/.agents/.venv/bin/python scripts/build_report_docx.py
```

## 实现要点

- **串行**：逐层候选生成（Apriori-gen 自连接 + 子集剪枝），每条事务展开 k-子集做水平计数。
- **并行**：L1 用 `flatMap + reduceByKey` 计数；Lk 在 driver 生成候选并广播，executor 端把事务展开成
  k-子集、只发射命中候选的项集，`reduceByKey` 精确求和。支持度是整数，两种实现结果必然一致。
- **输出格式**：`支持度\titem1,item2,...`，按 (项集长度, 支持度降序, 字典序) 排序，单分区输出。

## 环境说明（WSL 特有）

- **PySpark 不可用**：本机 WSL 的 virtioproxy 模式下，Java 进程绑定 `127.0.0.1` 的监听端口从其它进程
  连接会被拒绝（`ConnectionRefused`），而 PySpark 的 py4j gateway 恰好固定绑定 127.0.0.1，因此改用
  Java + Spark RDD API。
- **Spark on YARN**：必须额外设置 `spark.yarn.appMasterEnv.SPARK_LOCAL_IP=10.255.255.254`。否则 AM 用
  `localhost` 给 executor 传 `--hostname`，BlockManager 以 `localhost:port` 注册，跨 executor 取 shuffle
  数据时 `FetchFailed`。即便设置后，WSL 的回环端口转发仍不稳定，YARN 模式偶发 `FetchFailed`，重跑可成功；
  日常验证建议用 `local` 模式（结果完全相同）。
