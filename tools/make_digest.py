#!/usr/bin/env python
"""Build a daily Markdown digest from TrendRadar's generated HTML report.

Reads output/html/latest/daily.html (falls back to current.html) and writes
digest/YYYY-MM-DD.md + digest/latest.md.  Standard library only.
"""
import html
import pathlib
import re
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
CANDIDATES = [
    ROOT / "output" / "html" / "latest" / "daily.html",
    ROOT / "output" / "html" / "latest" / "current.html",
]


def strip_tags(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def read_report() -> str:
    for path in CANDIDATES:
        if path.exists():
            return path.read_text(encoding="utf-8")
    raise SystemExit("no report html found under output/html/latest/")


def parse_groups(doc: str):
    groups = []
    chunks = doc.split('<div class="word-group"')
    for chunk in chunks[1:]:
        # cut at the next group / section boundary
        for stop in ("<div class=\"standalone", "<div class=\"ai-analysis", "<footer", "<!--EMAIL_STRIP_START--><div class=\"tab-bar"):
            idx = chunk.find(stop)
            if idx > 0:
                chunk = chunk[:idx]
        name_m = re.search(r'<div class="word-name">(.*?)</div>', chunk, re.S)
        if not name_m:
            continue
        name = strip_tags(name_m.group(1))
        items = []
        for piece in chunk.split('<div class="news-item')[1:]:
            src = re.search(r'<span class="source-name">(.*?)</span>', piece, re.S)
            rank = re.search(r'<span class="rank-num[^"]*">(\d+)</span>', piece)
            link = re.search(
                r'<a href="([^"]+)"[^>]*class="news-link"[^>]*>(.*?)</a>', piece, re.S
            )
            if not link:
                continue
            items.append(
                {
                    "title": strip_tags(link.group(2)),
                    "url": html.unescape(link.group(1)),
                    "source": strip_tags(src.group(1)) if src else "",
                    "rank": rank.group(1) if rank else "",
                }
            )
        if items:
            groups.append({"name": name, "items": items})
    return groups


def parse_ai(doc: str):
    blocks = []
    for chunk in doc.split('<div class="ai-block"')[1:]:
        # stop at the next section boundary
        for stop in ("<div class=\"ai-analysis", "<div class=\"footer", "<!--EMAIL_STRIP_START--><script"):
            idx = chunk.find(stop)
            if idx > 0:
                chunk = chunk[:idx]
        title_m = re.search(r'<div class="ai-block-title">(.*?)</div>', chunk, re.S)
        body_m = re.search(r'<div class="ai-block-content">(.*?)</div>', chunk, re.S)
        if not title_m or not body_m:
            continue
        spans = re.findall(r"<span>([^<]+)</span>", title_m.group(1))
        title = spans[-1].strip() if spans else strip_tags(title_m.group(1))
        body = body_m.group(1)
        body = re.sub(r"<br\s*/?>", "\n", body, flags=re.I)
        body = strip_tags(body)
        blocks.append((title, body))
    return blocks


def main():
    doc = read_report()
    now_bj = datetime.now(timezone(timedelta(hours=8)))
    date_str = now_bj.strftime("%Y-%m-%d")
    ts_str = now_bj.strftime("%Y-%m-%d %H:%M")

    groups = parse_groups(doc)
    ai_blocks = parse_ai(doc)

    lines = [f"# TrendRadar 日报 · {date_str}", ""]
    lines.append(f"> 生成时间：{ts_str}（北京时间）")
    lines.append("")

    if ai_blocks:
        lines.append("## AI 分析")
        lines.append("")
        for title, body in ai_blocks:
            lines.append(f"### {title}")
            lines.append("")
            lines.append(body)
            lines.append("")

    if groups:
        lines.append("## 热点新闻（按主题）")
        lines.append("")
        for g in groups:
            lines.append(f"### {g['name']}（{len(g['items'])} 条）")
            lines.append("")
            for it in g["items"]:
                meta = []
                if it["source"]:
                    meta.append(it["source"])
                if it["rank"]:
                    meta.append(f"排名 {it['rank']}")
                suffix = f" — {' · '.join(meta)}" if meta else ""
                lines.append(f"- [{it['title']}]({it['url']}){suffix}")
            lines.append("")

    if not groups and not ai_blocks:
        lines.append("（今天没有命中关键词的新闻）")
        lines.append("")

    out_dir = ROOT / "digest"
    out_dir.mkdir(exist_ok=True)
    text = "\n".join(lines).rstrip() + "\n"
    (out_dir / f"{date_str}.md").write_text(text, encoding="utf-8")
    (out_dir / "latest.md").write_text(text, encoding="utf-8")
    print(f"digest written: digest/{date_str}.md ({len(text)} chars, {len(groups)} groups, {len(ai_blocks)} ai blocks)")


if __name__ == "__main__":
    main()
