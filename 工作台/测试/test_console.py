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
import jobs
from library import Index, ReadingServer, public


class SimulatedRuns(jobs.Runs):
    def start(self, key, request_id):
        super().start(key, request_id, spawn=lambda *a, **kw: SimpleNamespace(pid=os.getpid()))


class Suite(unittest.TestCase):
    def setUp(self):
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

    def test_all_four(self):
        prompts = []
        def fake(args, **kw):
            def communicate(text):
                prompts.append(text.decode())
                Path(args[args.index("-o")+1]).write_text("测试报告", encoding="utf8")
            return SimpleNamespace(pid=os.getpid(), returncode=0, communicate=communicate)
        for key in jobs.KEYS:
            rid = uuid4().hex
            data = {"task":key, "id":rid}
            self.assertEqual(self.request("/api/runs", data)[0], 202)
            self.assertEqual(self.request("/api/runs", data)[0], 202)
            self.assertEqual(self.request("/api/runs", dict(data, id=uuid4().hex))[0], 409)
            with patch.object(jobs, "cli", return_value="fake"), \
                 patch.object(subprocess, "run", return_value=SimpleNamespace(returncode=0)), \
                 patch.object(subprocess, "Popen", side_effect=fake):
                self.runs.execute(rid)
            latest = json.loads(self.request("/api/runs")[1])[0]
            self.assertEqual(latest["message"], "测试报告")
            self.assertEqual(latest["status"], "已返回")
            self.assertIn(jobs.definitions()[key]["prompt"], prompts[-1])
        self.assertEqual(len(prompts), 4)
        self.assertEqual(len(jobs.Runs(Path(self.temp.name)).history()), 4)

    def test_failed_login_and_crash(self):
        rid = uuid4().hex
        self.runs.start("review", rid)
        with patch.object(jobs, "cli", return_value="fake"), \
             patch.object(subprocess, "run", return_value=SimpleNamespace(returncode=1)):
            self.runs.execute(rid)
        self.assertEqual(self.runs.history()[0]["status"], "失败")
        self.runs.start("close", uuid4().hex)
        with patch.object(jobs,"alive",return_value=False):
            self.assertEqual(self.runs.history()[0]["status"], "中断")
        self.assertTrue(jobs.alive(os.getpid()))

    def test_race(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as pool:
            codes = list(pool.map(lambda k:self.request("/api/runs",{"task":k,"id":uuid4().hex})[0], jobs.KEYS))
        self.assertEqual(sorted(codes), [202, 409, 409, 409])
        self.assertEqual(len(self.runs.history()), 1)


if __name__ == "__main__":
    unittest.main()
