"""玄枢命理启动入口。运行 python run.py 即可启动后端并托管前端。"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import threading
import time
import webbrowser

HOST = "127.0.0.1"
PORT = 1234
REQUIRED = ["fastapi", "uvicorn", "httpx"]
REQUIREMENTS = ["fastapi>=0.110", "uvicorn>=0.27", "httpx>=0.27"]


def ensure_dependencies() -> None:
    missing = [pkg for pkg in REQUIRED if importlib.util.find_spec(pkg) is None]
    if not missing:
        return
    print("检测到缺少运行依赖：" + "、".join(missing))
    print("正在使用当前 Python 环境自动安装，请稍候")
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *REQUIREMENTS]
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        print("依赖安装失败，请手动执行：python -m pip install -r requirements.txt")
        sys.exit(1)


def open_browser() -> None:
    if os.environ.get("NO_BROWSER") == "1" or "--no-browser" in sys.argv:
        return
    time.sleep(1.2)
    try:
        webbrowser.open(f"http://{HOST}:{PORT}")
    except Exception:
        pass


def main() -> None:
    if sys.version_info < (3, 10):
        print("需要 Python 3.10 或更高版本")
        sys.exit(1)
    ensure_dependencies()
    try:
        import uvicorn
    except ImportError:
        print("uvicorn 未安装成功，请检查 Python 环境")
        sys.exit(1)

    print("=" * 52)
    print("  玄枢命理  周易智能推演框架")
    print(f"  访问地址  http://{HOST}:{PORT}")
    print("  按 Ctrl+C 可停止服务")
    print("=" * 52)
    if os.environ.get("NO_BROWSER") != "1" and "--no-browser" not in sys.argv:
        threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("app.server:app", host=HOST, port=PORT, log_level="info", access_log=False)


if __name__ == "__main__":
    main()
