"""Offline integration tests. All execution and history are isolated from real runs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "服务端"))
import server
import collect
import cycle
import sqlite3
from contextlib import closing
import jobs
from library import Index, ReadingServer, public


class SimulatedRuns(jobs.Runs):
    def start(self, key, request_id):
        super().start(key, request_id, spawn=lambda *a, **kw: SimpleNamespace(pid=os.getpid()))


class Suite(unittest.TestCase):
    def setUp(self):
        clock = patch.object(jobs, "now", return_value="2026-12-23T16:00:00+08:00")
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.runs = SimulatedRuns(Path(self.temp.name))
        self.lib = ReadingServer(0, Index())
        self.s = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Control)
        self.s.library = self.lib
        self.s.indexer = self.lib.indexer
        self.s.runs = self.runs
        self.s.token = "test-token"
        self.s.origin = "http://127.0.0.1:" + str(self.s.server_port)
        for service in (self.lib, self.s):
            threading.Thread(target=service.serve_forever, kwargs={"poll_interval":.01}, daemon=True).start()
            self.addCleanup(service.server_close)
            self.addCleanup(service.shutdown)

    def request(self, path, data=None, origin=None, library=False):
        http = HTTPConnection("127.0.0.1", (self.lib if library else self.s).server_port, timeout=15)
        try:
            http.request("GET" if data is None else "POST", path,
                         json.dumps(data) if data is not None else None,
                         {"Origin": origin or self.s.origin, "Content-Type":"application/json",
                          "X-GS-Token":self.s.token})
            r = http.getresponse()
            return r.status, r.read()
        finally:
            http.close()

    def test_jygs_manual_only(self):
        with patch("jygs.subprocess.run") as run:
            for path in ("/jygs", "/jygs.css", "/jygs.js", "/api/jygs"):
                self.assertEqual(self.request(path)[0], 200)
            valid = {"date": "2026-12-22"}
            self.assertEqual(self.request("/api/jygs", valid, self.lib.url)[0], 403)
            for value in ("2026-12-20", "2026-12-24", "2026-02-30", "../config.json", None):
                self.assertEqual(self.request("/api/jygs", {"date":value})[0], 400)
            self.assertEqual(self.request("/api/jygs", dict(valid, save=True))[0], 400)
            run.assert_not_called()
            run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(valid))
            with patch("jygs.Path.is_file", return_value=True):
                for _ in range(2):
                    self.assertEqual(self.request("/api/jygs", valid)[0], 200)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(run.call_args.args[0][1:], ["query.js", valid["date"]])
        self.assertEqual(self.runs.history(), [])

    def test_jygs_reconnect(self):
        import jygs
        from concurrent.futures import Future
        active = Future()
        active.set_result(({"date":"2026-12-22"}, 200))
        with patch.dict(jygs._active, {"2026-12-22":active}), patch("jygs._run") as run, patch("jygs.Path.is_file", return_value=True):
            self.assertEqual(self.request("/api/jygs", {"date":"2026-12-22"})[0], 200)
            self.assertEqual(self.request("/api/jygs", {"date":"2026-12-21"})[0], 409)
            run.assert_not_called()

    def test_read_only(self):
        for url in ("/", "/api/overview", "/api/runs"):
            self.assertEqual(self.request(url)[0], 200)
        self.assertEqual(self.runs.history(), [])
        for p in ("private/target.json", "管理/../config.json", "源码/.git/config", "知识节点/草稿/x.json",
                  "源码/secret.txt:ads", "数据库/GS_S.sqlite3", "管理/..\\config.json"):
            self.assertFalse(public(p))
        for p in ("/files/private/target.json", "/files/%2e%2e/config.json", "/files/config.json"):
            self.assertEqual(self.request(p, library=True)[0], 404)
        self.assertEqual(self.request("/files/README.md", library=True)[0], 200)
        self.assertEqual(self.request("/api/runs", {}, self.lib.url)[0], 403)
        self.assertEqual(self.request("/api/runs", {"task":"other", "id":uuid4().hex})[0], 400)
        self.assertEqual(self.runs.history(), [])

    def test_daily_button_times(self):
        data = json.loads(self.request("/api/overview")[1])
        self.assertEqual([t["key"] for t in data["tasks"]],
                         ["premarket","opening","update","compare","midday","closing"])
        def state(hm):
            self.clock.return_value = f"2026-12-23T{hm}:00+08:00"
            return json.loads(self.request("/api/day")[1])["states"]
        for key, early, start in [("premarket","05:59","06:00"), ("opening","09:29","09:30"),
                                  ("midday","11:29","11:30"), ("closing","14:59","15:00")]:
            self.assertTrue(state(early)[key]["block"])
            self.assertEqual(self.request("/api/runs",dict(task=key,id=uuid4().hex))[0],409)
            self.assertFalse(state(start)[key]["block"])
        self.assertFalse(state("00:00")["update"]["block"])
        self.assertFalse(state("00:00")["compare"]["block"])
        self.assertFalse(any(t["block"] for t in state("23:59").values()))
        self.assertEqual(self.runs.history(), [])

    def test_today_only_and_retries(self):
        for key,status in [("update","已入库"),("compare","已有记录"),("closing","待补资料"),
                           ("midday","不在时段"),("update","失败"),("premarket","已过时点")]:
            rid = uuid4().hex
            self.runs.start(key,rid)
            self.runs.finish(rid,status,"测试")
        def today():
            return json.loads(self.request("/api/day")[1])["states"]
        states = today()
        self.assertEqual({k for k,v in states.items() if v.get("result")},{"update","compare","closing"})
        self.assertTrue(states["closing"]["result"]["partial"])
        self.assertEqual(states["update"]["result"]["status"],"已入库")
        self.clock.return_value="2026-12-24T00:00:00+08:00"
        self.assertFalse(any(s.get("result") for s in today().values()))
        self.assertEqual(len(self.runs.history()),6)

    def test_research_dispatch(self):
        prompts = []
        def fake(args, **kw):
            def communicate(text):
                prompts.append(text.decode())
                Path(args[args.index("-o")+1]).write_text("测试报告", encoding="utf8")
            return SimpleNamespace(pid=os.getpid(), returncode=0, communicate=communicate)
        for key in jobs.KEYS:
            if key == "update":
                continue
            rid = uuid4().hex
            data = {"task":key, "id":rid}
            self.assertEqual(self.request("/api/runs", data)[0], 202)
            self.assertEqual(self.request("/api/runs", data)[0], 202)
            self.assertEqual(self.request("/api/runs", dict(data, id=uuid4().hex))[0], 409)
            with patch.object(cycle,"boundary",return_value=None), \
                 patch.object(cycle,"changed_days",return_value=["2026-12-22"]), \
                 patch.object(jobs, "cli", return_value="fake"), \
                 patch.object(subprocess, "run", return_value=SimpleNamespace(returncode=0)), \
                 patch.object(subprocess, "Popen", side_effect=fake):
                self.runs.execute(rid)
            latest = json.loads(self.request("/api/runs")[1])[0]
            self.assertIn("测试报告",latest["message"])
            self.assertEqual(latest["status"], "待核交付")
            self.assertIn(jobs.definitions()[key]["prompt"], prompts[-1])
        self.assertEqual(len(prompts), 5)
        self.assertEqual(len(jobs.Runs(Path(self.temp.name)).history()), 5)

    def test_failed_login_and_crash(self):
        rid = uuid4().hex
        self.runs.start("compare", rid)
        with patch.object(cycle,"boundary",return_value=None), \
             patch.object(jobs, "cli", return_value="fake"), \
             patch.object(subprocess, "run", return_value=SimpleNamespace(returncode=1)):
            self.runs.execute(rid)
        self.assertEqual(self.runs.history()[0]["status"], "失败")
        self.runs.start("closing", uuid4().hex)
        with patch.object(jobs,"alive",return_value=False):
            self.assertEqual(self.runs.history()[0]["status"], "中断")
        self.assertTrue(jobs.alive(os.getpid()))

    def test_native_only(self):
        rid = uuid4().hex
        self.runs.start("update",rid)
        with patch.object(jobs,"cli",side_effect=AssertionError("不可调用模型")), \
             patch.object(collect,"update",return_value=("已入库","测试")) as native:
            self.runs.execute(rid)
        native.assert_called_once()
        self.assertEqual(self.runs.history()[0]["status"],"已入库")

    def test_native_increment(self):
        root = Path(self.temp.name)
        (root/"图片库").mkdir()
        path = root/"main.sqlite3"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE posts(day,comment_count,image_count,url,media_zip)")
            db.execute("INSERT INTO posts VALUES('2026-12-21',4,1,'https://example.com/?__biz=test','2026-12')")
        with closing(sqlite3.connect(root/"图片库"/"2026-12.sqlite3")) as db, db:
            db.execute("CREATE TABLE media(id,data)")
        reader = root/"reader.exe"
        reader.touch()
        class Native:
            def __enter__(self):
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute("UPDATE posts SET comment_count=6")
                    db.execute("INSERT INTO posts VALUES('2026-12-22',1,0,'https://example.com/?__biz=test',NULL)")
                return SimpleNamespace(pid=os.getpid(),stdout=["备份完成 2026-12-22T10-30-00_123456".encode()],wait=lambda:0)
            def __exit__(self,*args):
                pass
        with patch.object(collect,"local",side_effect={"database":path,"reader":reader}.__getitem__), \
             patch.object(subprocess,"Popen",return_value=Native()) as native, \
             patch.object(subprocess,"run",return_value=SimpleNamespace(returncode=0)) as check:
            status,msg=collect.update({"started":"2026-12-22T10:30:00","id":"12345678"},lambda *a:None)
        self.assertEqual(native.call_args.args[0], [str(reader),"--update"])
        self.assertEqual(check.call_args.args[0], [str(reader),"--check"])
        self.assertEqual(status,"已入库")
        self.assertIn("新增文章 1 篇，留言及回复 3 条",msg)
        self.assertIn("2026-12-22T10-30-00_123456",msg)

    def test_boundaries(self):
        def check(k,hm):
            return cycle.boundary(k,"2026-12-22T"+hm+":00+08:00")
        with patch.object(cycle,"posted",return_value=False):
            for k,t in (("opening","10:00"),("midday","11:30"),("midday","12:59"),
                        ("closing","15:00"),("premarket","09:14")):
                self.assertIsNone(check(k,t))
            for k,t in (("opening","09:29"),("opening","11:30"),("midday","13:00"),
                        ("closing","14:59"),("premarket","09:15")):
                self.assertIsNotNone(check(k,t))
        with patch.object(cycle,"posted",return_value=True):
            self.assertEqual(check("opening","10:00")[0],"已有披露")
        with patch.object(cycle,"changed_days",return_value=[]):
            self.assertEqual(check("compare","19:00")[0],"待新证据")
        self.assertIn("00003_2026-12-22_预测.json",[p.name for p in cycle.source_files("opening","2026-12-22")[0]])

    def test_missing_wechat(self):
        class Native:
            def __enter__(self):
                return SimpleNamespace(pid=os.getpid(),stdout=["公众号与文章库不符".encode()],wait=lambda:3)
            def __exit__(self,*args):pass
        with patch.object(subprocess,"Popen",return_value=Native()):
            result=collect.update({},lambda *a:None)
        self.assertEqual(result[0],"未匹配列表")
        self.assertIn("不符",result[1])
        self.assertEqual(self.request("/api/profile",{})[0],404)

    def test_update_button_has_no_import_gate(self):
        self.assertNotIn(b"importProfile", self.request("/")[1])
        self.assertNotIn(b"target.json", self.request("/app.js")[1])
        self.assertNotIn("configured",json.loads(self.request("/api/overview")[1]))

    def test_race(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as pool:
            codes = list(pool.map(lambda k:self.request("/api/runs",{"task":k,"id":uuid4().hex})[0], jobs.KEYS))
        self.assertEqual(sorted(codes), [202]+[409]*5)
        self.assertEqual(len(self.runs.history()), 1)


if __name__ == "__main__":
    unittest.main()
