"""Build a compact, optional study snapshot. Do not copy article or comment data."""
import argparse
import json
import re
from pathlib import Path


def snapshot(page):
    raw = page.read_text(encoding="utf-8")
    payload = raw.split('<script id="dataset" type="application/json">', 1)[1].split("</script>", 1)[0]
    source = json.loads(payload)
    keys = "key id day pre tag note deep entry back extra stocks".split()
    articles = [{k: a[k] for k in keys if k in a} for a in source["A"]]
    ids, days = set(), set()
    for a in articles:
        if not re.fullmatch(r"\d{5,15}-[1-9]\d?", a["id"]) or a["id"] in ids:
            raise ValueError("文章标识异常")
        ids.add(a["id"])
        if a["key"] != a["day"][5:].replace("-", "") or a["key"] in days:
            raise ValueError("研究日期异常")
        days.add(a["key"])
        if a["pre"] not in source["M"]:
            raise ValueError("缺前一交易日行情")
    refs = set(re.findall(r'#d(\d{4})', source["summary"]))
    for a in articles:
        refs.update(row[3] for row in a.get("entry", []) if row[3] != "-")
        refs.update(row[0] for row in a.get("back", []))
        refs.update(row[1] for row in a.get("extra", []))
    for m in source["ms"].values():
        refs.update(m[2].split())
    if not refs <= days:
        raise ValueError("报告中的逐篇链接有缺失")
    out = {k: source[k] for k in ("M", "sources", "ms", "summary", "outline")}
    for v in out["M"].values():
        v.pop("leaders", None)
    out["A"] = articles
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("page", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    data = snapshot(args.page)
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("研究快照", len(data["A"]), "篇，", len(data["outline"]), "章")

