"""Build a synthetic sample from the public schema. Never read a production DB."""
import base64
import io
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assets
import increment
import wxdata
import wximages


def prepare_sample(number, day, *, silent=False, missing_image=False):
    """Exercise the production parser and image storage with local fixtures."""
    title = f"演示文章 {number}"
    labels = [] if silent else [
        "留言 2", "示例读者，浙江，今天，测试留言与配图", "赞", "3",
        "GS_S，作者，今天，模拟回复", "已无更多数据",
    ]
    targets = [dict(area="body", index=1, token="article")]
    if not silent:
        targets.append(dict(area="comment", index=1, token="reply", card=True))
    snapshot = dict(
        mode="article", biz=wxdata.BIZ, mid=str(9000000000 + number),
        idx="1", sn="0" * 32, captured=wxdata.now(), title=title,
        date=day.strftime("%Y年%m月%d日 10:00"),
        body=["这是一篇虚构的测试文章。", wximages.PLACEHOLDER, "用来核对图片、留言和搜索功能。"],
        body_top=[60, 100, 140], labels=labels, left=[0, 12, 0, 0, 72, 0],
        targets=targets, folds=0,
    )

    def capture(cmd, arg):
        if cmd != "capture":
            raise AssertionError(cmd)
        if missing_image:
            return {"mode": "missing"}
        aid, token = arg.split("|")
        out = io.BytesIO()
        color = "#185d51" if token == "article" else "#e5a756"
        Image.new("RGB", (144, 48), color).save(out, format="PNG")
        return dict(mode="pixels", aid=aid, token=token,
                    png=base64.b64encode(out.getvalue()).decode("ascii"))

    with patch.object(wximages, "article_images", return_value=[]), \
         patch.object(wximages, "public_image", side_effect=AssertionError("network")):
        return increment.prepare(capture, snapshot)


def create(file):
    """Create only a new file. Refuse to open an existing database for writing."""
    from datetime import date
    file = Path(file)
    with file.open("xb"):
        pass
    with closing(sqlite3.connect(file)) as db:
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        info = dict(start="2025-01-01", end="2025-01-01", legacy=0, ok=0,
                    partial=0, silent=0, unknown=0, shortfall=0,
                    mismatches=0, missing_payload=0, storage="仅作演示")
        with db:
            db.executemany("INSERT INTO info VALUES (?,?)",
                           [(k, assets.js(v)) for k, v in info.items()])
        for number, day in enumerate((date(2025, 1, 1), date(2025, 2, 1)), 1):
            post, rows = prepare_sample(number, day, silent=number == 1)
            # Keep demo links local and distinguish example rows from the archive.
            post = (*post[:4], "#" + post[0], "模拟数据", *post[6:])
            increment.persist(db, post, rows)
        assets.verify(db)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("请只提供一个已存在的演示输出目录。")
    target = Path(sys.argv[1]).resolve(strict=True) / "GS_S.sqlite3"
    create(target)
    print("已写入虚构示例", target)
