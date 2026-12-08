#!/usr/bin/env python3
"""抓取 xkcd 博客（blog.xkcd.com）全部博文，保存为每篇一个纯文本文件。

索引页 /page/N/ 上每篇文章都带完整正文，因此只需抓 14 个索引页。
带本地缓存（data/html/pN.html）与礼貌限速，重复运行不会重新下载。
"""
import argparse
import re
import time
import unicodedata
from pathlib import Path
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (X11; Linux x86_64) bigdata-course-exp4/1.0"


def fetch(url: str, cache: Path, delay: float) -> str:
    if cache.exists() and cache.stat().st_size > 10_000:
        return cache.read_text(encoding="utf-8", errors="ignore")
    for attempt in range(4):
        try:
            req = Request(url, headers={"User-Agent": UA})
            with urlopen(req, timeout=40) as resp:
                html = resp.read().decode("utf-8", "ignore")
            cache.write_text(html, encoding="utf-8")
            time.sleep(delay)
            return html
        except Exception as exc:  # noqa: BLE001
            time.sleep(delay * (attempt + 2))
            print(f"  重试 {attempt + 1}: {url} ({exc})")
    raise RuntimeError(f"抓取失败: {url}")


def clean_text(node) -> str:
    for tag in node.select("script, style, figure, noscript, .sharedaddy, .jp-relatedposts"):
        tag.decompose()
    text = node.get_text(" ")
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=14, help="索引页数量")
    ap.add_argument("--delay", type=float, default=5.0, help="两次请求的间隔（秒）")
    args = ap.parse_args()

    html_dir = ROOT / "data/html"
    post_dir = ROOT / "data/posts"
    html_dir.mkdir(parents=True, exist_ok=True)
    post_dir.mkdir(parents=True, exist_ok=True)

    seen = set()
    written = 0
    for page in range(1, args.pages + 1):
        url = "https://blog.xkcd.com/" if page == 1 else f"https://blog.xkcd.com/page/{page}/"
        html = fetch(url, html_dir / f"p{page}.html", args.delay)
        soup = BeautifulSoup(html, "html.parser")
        posts = soup.select("article.entry")
        print(f"page {page}: {len(posts)} 篇")

        for art in posts:
            title_tag = art.select_one("h2.entry-title a")
            body = art.select_one(".entry-content")
            if not title_tag or not body:
                continue
            link = title_tag.get("href", "")
            m = re.search(r"blog\.xkcd\.com/(\d{4}/\d{2}/\d{2})/([^/]+)/?", link)
            if not m or link in seen:
                continue
            seen.add(link)
            date_path = m.group(1).replace("/", "-")
            slug = re.sub(r"[^a-z0-9]+", "-", m.group(2).lower()).strip("-")[:60]
            text = clean_text(body)
            if len(text.split()) < 100:  # 纯图片/公告类短文，丢弃
                continue
            name = f"{date_path}-{slug}.txt"
            (post_dir / name).write_text(text + "\n", encoding="utf-8")
            written += 1

    print(f"完成：共 {written} 篇博文 -> {post_dir}")


if __name__ == "__main__":
    main()
