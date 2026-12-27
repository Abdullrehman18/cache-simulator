"""Launch/close behaviour of the GUI server. Run: python test_gui.py (app must be closed)"""
import subprocess
import sys
import time
import urllib.request

URL = "http://127.0.0.1:8765"
CMD = [sys.executable, "gui.py", "--no-browser"]


def get(path, data=None):
    return urllib.request.urlopen(URL + path, data=data, timeout=60).read()


if __name__ == "__main__":
    app = subprocess.Popen(CMD)
    try:
        time.sleep(2)
        assert app.poll() is None, "server did not start"
        assert subprocess.run(CMD, timeout=15).returncode == 0  # second launch reuses the first
        get("/"); get("/")                  # two windows open
        get("/api/bye", b""); time.sleep(6)
        assert app.poll() is None, "closing one window killed the other"
        get("/api/bye", b""); get("/"); time.sleep(6)
        assert app.poll() is None, "reload killed the server"
        assert b'"hits": 501112' in get("/api/run?trace=matmul_ijk_N64.txt&size=16384&block=32&assoc=4&policy=LRU")
        get("/api/bye", b""); time.sleep(6)
        assert app.poll() == 0, "server kept running after the last window closed"
        print("ok test_gui")
    finally:
        if app.poll() is None:
            app.kill()
