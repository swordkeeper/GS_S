"""Offline regression tests. No actual account, WeChat client or articles needed."""
import datetime as dt
import hashlib
import json
import sqlite3
import tempfile
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

import sample
import assets
import increment
import reader
import wxdata
import wxnav


class Feed:
    """One archived card after 24 new cards, with only ten initially loaded."""
    def __init__(self):
        self.loaded = 10
        self.active = None
        self.closed = []
        self.days = [dt.date(2025, 2, 1) + dt.timedelta(days=n)
                     for n in reversed(range(1, 25))]
        self.cards = [f"{day} 模拟新文{i} 阅读 100" for i, day in enumerate(self.days)]
        self.cards.append("2025-02-01 演示文章 2 阅读 10")

    def __call__(self, cmd, arg=""):
        if cmd in ("start", "read") and self.active is None:
            return dict(mode="profile", cards=self.cards[:self.loaded])
        if cmd == "read":
            i = self.active
            return dict(
                mode="article", biz=wxdata.BIZ, mid=str(9100000000 + i),
                idx="1", sn="0" * 32, title=f"模拟新文{i}", captured=wxdata.now(),
                date=self.days[i].strftime("%Y年%m月%d日 10:20"),
                body=["示例正文"], folds=0, targets=[],
                labels=["留言 2", "甲，上海，今天，问", "GS_S，作者，今天，答", "已无更多数据"],
                left=[0, 10, 70, 0],
            )
        if cmd == "open":
            assert self.active is None
            self.active = self.cards.index(arg)
            assert self.active < min(24, self.loaded)
        elif cmd == "next":
            self.loaded += 10
        elif cmd == "return":
            assert arg == f"{9100000000 + self.active}-1"
            self.closed.append(arg)
            self.active = None
        else:
            raise AssertionError(cmd)
        return {"mode": "ok"}


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.known={str(i):dict(aid=str(i),day="2026-12-21",title=f"模拟文章{i}") for i in (1,2)}
        self.profile=dict(hwnd=1,name="演示",profile="id",match=False,other=False,
                          cards=["模拟文章1 阅读 10","模拟文章2 阅读 20"])
    def test_unique_links_or_history(self):
        self.assertEqual(wxnav.select_profile([self.profile],self.known)[1],1)
        direct=dict(self.profile,hwnd=2,match=True,cards=["未收录 阅读 15"])
        self.assertEqual(wxnav.select_profile([self.profile,direct],self.known),(direct,2))
        new=dict(self.profile,cards=["2026-12-22 未收录 阅读 15"])
        self.assertEqual(wxnav.select_profile([new],self.known)[1],0)
    def test_reject_ambiguous_or_wrong(self):
        for candidates in ([],[dict(self.profile,other=True)],[self.profile,dict(self.profile,hwnd=2)],
                           [dict(self.profile,cards=["模拟文章1 阅读 10"]*2)]):
            with self.assertRaises(wxnav.DiscoveryError):
                wxnav.select_profile(candidates,self.known)
        with self.assertRaises(ValueError):
            wxdata.identity(dict(biz="other",mid="12345678",idx="1",sn="a"*32))
    def test_archive_identity(self):
        from project_settings import archive_biz
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE posts(url)")
        with self.assertRaises(ValueError):archive_biz(db)
        db.execute("INSERT INTO posts VALUES('https://mp.weixin.qq.com/s?__biz=demo%3D')")
        self.assertEqual(archive_biz(db),"demo=")
        db.execute("INSERT INTO posts VALUES('https://mp.weixin.qq.com/s?__biz=other')")
        with self.assertRaises(ValueError):archive_biz(db)


class PortableTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        sample.create(self.path)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.view = reader.connect(self.path)
        self.addCleanup(self.view.close)

    def test_backup_archive(self):
        folder=self.path.parent/"bak"
        increment.backup_archive(self.path,folder)
        self.assertEqual(reader.catalog(folder/self.path.name),reader.catalog(self.path))
        with increment.closing(reader.connect(folder/self.path.name)) as copy:
            assets.verify(copy)

    def test_study_snapshot_and_reader_shell(self):
        path = Path(__file__).resolve().parents[1] / "export_study.py"
        spec = importlib.util.spec_from_file_location("export_study", path)
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        post = reader.catalog(self.path)["posts"][0]
        key = post["day"][5:].replace("-", "")
        demo = {"M":{"prior":{}}, "sources":[], "ms":{}, "summary":"#d" + key, "outline":[],
                "pics":{"extra":"do not copy"}, "A":[dict(post, key=key, pre="prior",
                body=["original"],cs=["comments"], tag="example", stocks=[])]}
        page = self.path.parent / "test.html"
        def save():
            page.write_text('<script id="dataset" type="application/json">'+json.dumps(demo)
                            +'</script>', encoding="utf-8")
        save()
        snap = exporter.snapshot(page)
        self.assertNotIn("pics",snap)
        self.assertNotIn("body",snap["A"][0])
        self.assertNotIn("cs",snap["A"][0])
        self.assertEqual(snap["A"][0]["id"],post["id"])
        study = page.with_suffix(".json")
        study.write_bytes(reader.encode(snap))
        with reader.Server(self.path,0,study) as srv:
            self.assertEqual(json.loads(srv.study),snap)
        with reader.Server(self.path,0,None) as srv:
            self.assertEqual(json.loads(srv.study),{})
        demo["summary"]="#d9999"
        save()
        with self.assertRaises(ValueError):
            exporter.snapshot(page)
        shell = reader.reader_page().decode("utf-8")
        for phrase in ("function renderStudy(", "function openReport(", 'id="research"', ".sideTools"):
            self.assertIn(phrase, shell)
        self.assertNotIn("/*STUDY_", shell)

    def test_demo_will_not_replace_existing_file(self):
        with self.assertRaises(FileExistsError):
            sample.create(self.path)
        self.assertEqual(reader.catalog(self.path)["info"]["posts"], 2)

    def test_search_image_and_thread(self):
        hit = reader.search(reader.text_index(self.path), "模拟回复")[0]
        self.assertEqual(hit["seq"], 2)
        post = reader.get_post(self.view, hit["id"])
        first, reply = post["comments"]
        self.assertEqual((first["likes"], reply["parent_seq"], reply["author"]), (3, 1, 1))
        for ref in [post["body"][1]["image"], first["images"][0]]:
            data = reader.image(self.view, hit["id"], ref["file"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), ref["sha256"])
        with self.assertRaises(sqlite3.OperationalError):
            self.view.execute("INSERT INTO info VALUES ('write_test','0')")

    def test_paging_and_idempotence(self):
        first, second = Feed(), Feed()
        with patch.object(wxnav.time, "sleep"):
            self.assertEqual(increment.collect(self.db, first, 0, lambda _: None), (24, 0))
            self.assertEqual(increment.collect(self.db, second, 0, lambda _: None), (0, 0))
        self.assertEqual(first.loaded, 30)
        self.assertEqual(len(set(first.closed)), 24)
        self.assertEqual(second.closed, [])
        meta = reader.catalog(self.path)["info"]
        self.assertEqual((meta["posts"], meta["comments"]), (26, 50))
        assets.verify(self.db)

    def test_refresh_existing_thread(self):
        post, rows = sample.prepare_sample(32, dt.date.today())
        self.assertTrue(increment.persist(self.db, post, rows))
        new = list(rows[0])
        new[1],new[2],new[9]=999,None,"新增问题"
        incoming=[tuple(new)]+rows
        self.assertTrue(increment.persist(self.db, post, incoming))
        self.assertFalse(increment.persist(self.db, post, incoming))
        saved=self.db.execute("SELECT seq,text FROM comments WHERE post_id=? ORDER BY seq",(post[0],)).fetchall()
        self.assertEqual(len(saved),len(rows)+1)
        self.assertEqual(saved[-1][1],"新增问题")
        self.assertEqual(saved[0][0],rows[0][1])
        assets.verify(self.db)

    def test_recent_silent_post_gains_thread_once(self):
        today = dt.date.fromisoformat(wxdata.now()[:10])
        post, empty = sample.prepare_sample(30, today, silent=True)
        self.assertTrue(increment.persist(self.db, post, empty))
        self.assertTrue(increment.archive(self.db)[post[0]]["retry"])
        later, replies = sample.prepare_sample(30, today)
        self.assertTrue(increment.persist(self.db, later, replies))
        self.assertFalse(increment.persist(self.db, later, replies))
        self.assertFalse(increment.archive(self.db)[post[0]]["retry"])
        self.assertEqual(reader.get_post(self.view, post[0])["body"], json.loads(post[12]))
        assets.verify(self.db)

    def test_missing_picture_retries_without_writing(self):
        with self.assertRaises(increment.Retry):
            sample.prepare_sample(5, dt.date(2025, 2, 15), missing_image=True)
        self.assertEqual(reader.catalog(self.path)["info"]["posts"], 2)

    def test_rollback_on_invalid_comment(self):
        post, rows = sample.prepare_sample(50, dt.date(2025, 3, 15))
        with self.assertRaises(sqlite3.IntegrityError):
            increment.persist(self.db, post, rows + rows[:1])
        self.assertIsNone(reader.get_post(self.view, post[0]))
        self.assertEqual(reader.catalog(self.path)["info"]["posts"], 2)
        assets.verify(self.db)


class ShardedTests(PortableTests):
    def setUp(self):
        super().setUp()
        self.db.execute("PRAGMA user_version=2")

    def test_direct_shard(self):
        post, rows = sample.prepare_sample(32, dt.date.today())
        increment.persist(self.db, post, rows)
        month = self.db.execute("SELECT media_zip FROM posts WHERE id=?", (post[0],)).fetchone()[0]
        self.assertEqual(month, post[1][:7])
        self.assertEqual(assets.read_media(self.view, post[0], month), post[14])
        path = assets.media_path(self.db, month)
        path.rename(path.with_suffix(".missing"))
        with self.assertRaises(sqlite3.OperationalError):
            assets.read_media(self.view, post[0], month)
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
