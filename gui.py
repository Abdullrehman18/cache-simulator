"""Web GUI for the cache simulator (liquid-glass design, light/dark mode).

Run:  python gui.py            -> opens http://127.0.0.1:8765 in your browser
      python gui.py --no-browser
Uses only the Python standard library. Simulation runs in Python via cache_sim.Cache,
so results are identical to the command-line simulator.
"""
import json
import os
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from cache_sim import Cache, read_trace

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, "frozen", False)  # True when running as the packaged .exe
RES = getattr(sys, "_MEIPASS", HERE)    # bundled read-only files (web page)
# Installed app can't write to Program Files, so traces live in the user's AppData.
DATA = os.path.join(os.environ.get("LOCALAPPDATA", HERE), "CacheSimulator") if FROZEN else HERE
TRACES = os.path.join(DATA, "traces")
PAGE = os.path.join(RES, "web", "index.html")
EDGE = [os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe")]
PORT = 8765
MAX_SIZE = 16 * 1024 * 1024  # refuse absurd capacities that would allocate huge set tables


def trace_names():
    return sorted(f for f in os.listdir(TRACES) if f.endswith(".txt")) if os.path.isdir(TRACES) else []


generating = threading.Event()


def ensure_traces():
    """First launch of the installed app: run the workloads to create the traces."""
    if trace_names():
        return
    generating.set()
    try:
        import workloads
        workloads.OUT = TRACES
        workloads.main()
    finally:
        generating.clear()


@lru_cache(maxsize=2)  # re-running the same trace skips the ~1 s file parse
def load(name):
    return read_trace(os.path.join(TRACES, name))


def simulate(q):
    name = q["trace"]
    if name not in trace_names():  # whitelist also blocks path traversal
        raise ValueError(f"unknown trace '{name}' — run python workloads.py first")
    size = int(q["size"])
    if not 0 < size <= MAX_SIZE:
        raise ValueError("cache size out of range")
    c = Cache(size, int(q["block"]), q["assoc"], q.get("policy", "LRU"))
    s = c.run(load(name))
    return {**s, "trace": name, "size": c.size, "block": c.block, "assoc": c.assoc,
            "sets": c.num_sets, "policy": c.policy,
            "index_bits": c.index_bits, "offset_bits": c.offset_bits}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/":
                self.server.window_opened()
                with open(PAGE, "rb") as f:
                    return self.reply(200, f.read(), "text/html; charset=utf-8")
            if url.path == "/api/traces":
                return self.reply_json(200, {"traces": trace_names(), "generating": generating.is_set()})
            if url.path == "/api/bye":  # window closed (or reloaded: "/" cancels this)
                self.server.window_closed()
                return self.reply_json(200, {})
            if url.path == "/api/run":
                return self.reply_json(200, simulate(q))
            self.reply_json(404, {"error": "not found"})
        except KeyError as e:
            self.reply_json(400, {"error": f"missing parameter {e}"})
        except ValueError as e:
            self.reply_json(400, {"error": str(e)})

    def reply_json(self, code, obj):
        self.reply(code, json.dumps(obj).encode(), "application/json")

    def reply(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET  # navigator.sendBeacon posts

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows SO_REUSEADDR lets two servers share one port, so a second launch
    # would silently talk to the first one.
    allow_reuse_address = os.name != "nt"

    def __init__(self, *args):
        self.lock = threading.Lock()
        self.windows = 0
        self.timer = None
        super().__init__(*args)

    def window_opened(self):
        with self.lock:
            self.windows += 1
            if self.timer:
                self.timer.cancel()

    def window_closed(self):
        """Exit shortly after the last window closes; a reload reopens "/" in time."""
        with self.lock:
            self.windows = max(0, self.windows - 1)
            if self.timer:
                self.timer.cancel()
            if self.windows == 0:
                self.timer = threading.Timer(4, self.shutdown)
                self.timer.start()


def already_running(url):
    try:
        with urllib.request.urlopen(url + "/api/traces", timeout=3) as r:
            return "traces" in json.load(r)
    except (OSError, ValueError, TypeError):
        return False


def open_window(url):
    """Edge --app gives a plain app window (no tabs/address bar); else default browser."""
    edge = next((p for p in EDGE if os.path.isfile(p)), None)
    if edge:
        subprocess.Popen([edge, f"--app={url}", "--window-size=1280,860"])
    else:
        webbrowser.open(url)


def main():
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:  # port busy: reuse our own running app, else let the OS pick a port
        url = f"http://127.0.0.1:{PORT}"
        if already_running(url):
            print(f"Cache Simulator is already running at {url}")
            if "--no-browser" not in sys.argv:
                open_window(url)
            return
        server = Server(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"Cache Simulator GUI running at {url}  (close the window or Ctrl+C to stop)")
    threading.Thread(target=ensure_traces, daemon=True).start()
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, open_window, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
