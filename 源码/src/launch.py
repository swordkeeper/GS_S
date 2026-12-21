import sys
import reader
if sys.stdout:sys.stdout.reconfigure(encoding="utf-8",errors="replace")
try:
    sys.exit(reader.main() or 0)
except (Exception, KeyboardInterrupt) as exc:
    print("本次已停止，已入库的文章会保留。",exc)
    if len(sys.argv)==1 and sys.stdin.isatty():
        input("按回车关闭。")
    sys.exit(1)
