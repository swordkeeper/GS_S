"""Compare our release with local sources without launching the program."""
import argparse
import hashlib
import marshal
import sys
from pathlib import Path
from types import CodeType

from PyInstaller.archive.readers import CArchiveReader

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check(exe):
    require(sys.version_info[:2] == (3, 12), "请使用与发行程序一致的 Python 3.12。")
    archive = CArchiveReader(str(exe))
    mapping = {n.replace("\\", "/"): n for n in archive.toc}
    names = (
        "project_settings.py", "reader.py", "increment.py", "wxdata.py", "wximages.py", "wxnav.py",
        "assets.py", "reading.html", "study.css", "study.js", "components/WeChatReader.cs", "components/ImageCapture.cs"
    )
    for name in names:
        require(name in mapping, f"缺少源文件 {name}")
        contents = (ROOT / "src" / name).read_bytes()
        require(archive.extract(mapping[name]) == contents, f"内容有变化 {name}")
        print("一致", name)
    require("WeChatReader.exe" in mapping, "缺失编译后的微信组件。")
    # marshal data must only be read from trusted builds of this project.
    original = marshal.loads(archive.extract("launch"))
    require(isinstance(original, CodeType), "启动入口类型异常。")
    compiled = compile((ROOT / "src/launch.py").read_bytes(), original.co_filename, "exec")
    for attr in ("co_code", "co_consts", "co_names", "co_exceptiontable"):
        require(getattr(original, attr) == getattr(compiled, attr), f"启动入口不一致 {attr}")
    require((ROOT / "一键更新.cmd.in").read_bytes() == exe.with_name("一键更新.cmd").read_bytes(),
            "更新入口与模板不同。")
    print("启动指令、常量及更新入口一致。")
    print("SHA-256", hashlib.sha256(exe.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="仅用于本项目自己构建的可信程序。")
    cli.add_argument("exe", type=Path)
    check(cli.parse_args().exe.resolve(strict=True))
