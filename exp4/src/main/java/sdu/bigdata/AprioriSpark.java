package sdu.bigdata;

import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.spark.SparkConf;
import org.apache.spark.api.java.JavaPairRDD;
import org.apache.spark.api.java.JavaRDD;
import org.apache.spark.api.java.JavaSparkContext;
import org.apache.spark.broadcast.Broadcast;
import scala.Tuple2;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

/**
 * 实验四：频繁项集挖掘（Apriori）的 Spark 并行实现。
 *
 * <p>逐层（level-wise）生成候选 k-项集：
 * <ol>
 *   <li>L1：map 每条事务展开单词 -> (word,1)，reduceByKey 得到精确支持度；</li>
 *   <li>Lk：driver 端用 Apriori-gen 生成候选，广播到各 executor；</li>
 *   <li>map 端把每条事务展开为 k-子集，仅保留命中候选的子集并发射 (itemset,1)；</li>
 *   <li>reduceByKey 精确计数，driver 收集后按 minSup 过滤，进入下一层。</li>
 * </ol>
 * 支持度是整数计数，不存在浮点误差，因此结果与串行实现逐字节一致。</p>
 *
 * <p>用法: AprioriSpark &lt;输入事务表&gt; &lt;输出目录&gt; [minSup] [maxLen]</p>
 */
public class AprioriSpark {

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("用法: AprioriSpark <输入事务表> <输出目录> [minSup=8] [maxLen=3]");
            System.exit(2);
        }
        String input = args[0];
        String output = args[1];
        int minSup = args.length >= 3 ? Integer.parseInt(args[2]) : 8;
        int maxLen = args.length >= 4 ? Integer.parseInt(args[3]) : 3;

        SparkConf conf = new SparkConf().setAppName("Apriori-xkcd-blog");
        if (!conf.contains("spark.master")) {
            conf.setMaster("local[*]");
        }
        JavaSparkContext sc = new JavaSparkContext(conf);
        sc.setLogLevel("WARN");

        Path out = new Path(output);
        FileSystem fs = out.getFileSystem(sc.hadoopConfiguration());
        if (fs.exists(out)) {
            fs.delete(out, true);
        }

        // 事务: post_id \t w1,w2,...  （每个单词在同一篇博文中只出现一次）
        JavaRDD<List<String>> txs = sc.textFile(input, 4).map(line -> {
            String[] parts = line.split("\t", 2);
            return (List<String>) new ArrayList<>(new LinkedHashSet<>(List.of(parts[1].split(","))));
        }).cache();
        long nDocs = txs.count();
        System.out.println("文档=" + nDocs + "  分区数=" + txs.getNumPartitions() + "  minSup=" + minSup);

        long t0 = System.currentTimeMillis();

        // ---------- L1 ----------
        JavaPairRDD<String, Integer> counts = txs.flatMapToPair(tx -> {
            List<Tuple2<String, Integer>> out2 = new ArrayList<>(tx.size());
            for (String w : tx) {
                out2.add(new Tuple2<>(w, 1));
            }
            return out2.iterator();
        }).reduceByKey(Integer::sum).cache();

        long allWords = counts.count();
        Map<String, Integer> freq = new TreeMap<>();
        for (Tuple2<String, Integer> t : counts.filter(t -> t._2() >= minSup).collect()) {
            freq.put(t._1(), t._2());
        }
        counts.unpersist();
        StringBuilder stats = new StringBuilder("各层候选/频繁项集数: L1: " + allWords + "->" + freq.size());
        List<Map<String, Integer>> levels = new ArrayList<>();
        levels.add(freq);
        Set<String> vocab = new HashSet<>(freq.keySet());

        // ---------- L2..LmaxLen ----------
        for (int k = 2; k <= maxLen && !freq.isEmpty(); k++) {
            final int kk = k;
            Set<String> cands = aprioriGen(freq.keySet(), k);
            if (cands.isEmpty()) {
                break;
            }
            Broadcast<Set<String>> bc = sc.broadcast(cands);
            Broadcast<Set<String>> bv = sc.broadcast(vocab);

            List<Tuple2<String, Integer>> collected = txs.flatMapToPair(tx -> {
                List<String> items = new ArrayList<>();
                for (String w : tx) {
                    if (bv.value().contains(w)) {
                        items.add(w);
                    }
                }
                List<Tuple2<String, Integer>> out2 = new ArrayList<>();
                if (items.size() >= kk) {
                    genSubsets(items, kk, 0, new ArrayList<>(), bc.value(), out2);
                }
                return out2.iterator();
            }).reduceByKey(Integer::sum)
              .filter(t -> t._2() >= minSup)
              .collect();

            Map<String, Integer> next = new TreeMap<>();
            for (Tuple2<String, Integer> t : collected) {
                next.put(t._1(), t._2());
            }
            if (next.isEmpty()) {
                break;
            }
            stats.append(", L").append(k).append(": ").append(cands.size()).append("->").append(next.size());
            levels.add(next);
            freq = next;
            vocab.clear();
            for (String key : next.keySet()) {
                vocab.addAll(List.of(key.split(",")));
            }
            bv.destroy();
            bc.destroy();
        }

        // ---------- 输出：与串行实现相同的排序 ----------
        List<Row> rows = new ArrayList<>();
        for (Map<String, Integer> level : levels) {
            for (Map.Entry<String, Integer> e : level.entrySet()) {
                rows.add(new Row(e.getValue(), e.getKey()));
            }
        }
        rows.sort(Comparator.comparingInt(Row::itemCount)
                .thenComparing(Comparator.comparingInt(Row::support).reversed())
                .thenComparing(r -> r.items));

        List<String> lines = new ArrayList<>(rows.size());
        for (Row r : rows) {
            lines.add(r.support + "\t" + r.items);
        }
        sc.parallelize(lines, 1).saveAsTextFile(output);

        long ms = System.currentTimeMillis() - t0;
        System.out.println(stats);
        System.out.println("挖掘耗时 " + String.format("%.2f", ms / 1000.0) + " s -> " + output);

        System.out.println("支持度最高的 10 个多项集:");
        rows.stream().filter(r -> r.itemCount() > 1).limit(10)
            .forEach(r -> System.out.println("  " + String.format("%3d", r.support)
                    + "  " + r.items.replace(",", " + ")));

        sc.stop();
    }

    /** F_{k-1} 自连接 + 所有 k-1 子集必须频繁的剪枝。itemset 用逗号连接的单词表示。 */
    private static Set<String> aprioriGen(Set<String> prevKeys, int k) {
        List<String> prev = new ArrayList<>(prevKeys);
        java.util.Collections.sort(prev);
        Set<String> prevSet = new HashSet<>(prev);
        Set<String> out = new LinkedHashSet<>();
        for (int i = 0; i < prev.size(); i++) {
            String[] a = prev.get(i).split(",");
            for (int j = i + 1; j < prev.size(); j++) {
                String[] b = prev.get(j).split(",");
                int p = 0;
                while (p < k - 2 && a[p].equals(b[p])) {
                    p++;
                }
                if (p < k - 2) {
                    break;  // 按字典序，前缀不同之后不会再有可连接的项
                }
                String cand = prev.get(i) + "," + b[k - 2];
                boolean ok = true;
                String[] c = cand.split(",");
                for (int drop = 0; drop < k; drop++) {
                    StringBuilder sb = new StringBuilder();
                    for (int q = 0; q < k; q++) {
                        if (q == drop) {
                            continue;
                        }
                        if (sb.length() > 0) {
                            sb.append(',');
                        }
                        sb.append(c[q]);
                    }
                    if (!prevSet.contains(sb.toString())) {
                        ok = false;
                        break;
                    }
                }
                if (ok) {
                    out.add(cand);
                }
            }
        }
        return out;
    }

    /** 枚举 items 的 k-组合，命中候选集则发射 (itemset,1)。 */
    private static void genSubsets(List<String> items, int k, int start,
                                   List<String> cur, Set<String> cand,
                                   List<Tuple2<String, Integer>> out) {
        if (cur.size() == k) {
            String key = String.join(",", cur);
            if (cand.contains(key)) {
                out.add(new Tuple2<>(key, 1));
            }
            return;
        }
        for (int i = start; i <= items.size() - (k - cur.size()); i++) {
            cur.add(items.get(i));
            genSubsets(items, k, i + 1, cur, cand, out);
            cur.remove(cur.size() - 1);
        }
    }

    private static final class Row {
        final int support;
        final String items;

        Row(int support, String items) {
            this.support = support;
            this.items = items;
        }

        int itemCount() {
            return items.split(",").length;
        }

        int support() {
            return support;
        }
    }
}
