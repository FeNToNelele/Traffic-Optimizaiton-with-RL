"""The web app: choose a town, let it calculate, look at every junction's plan.

    python -m lampion.app

Opens http://127.0.0.1:8421 in the browser. Only this computer can reach it. One town is calculated at a time, by
lampion.city in a separate process.
"""

import argparse
import json
import re
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from lampion import city
from lampion.osm_import import ROOT

WEB = Path(__file__).resolve().parent / "web"
PAGES = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"), "/app.js": ("app.js", "text/javascript"),
         "/serif.woff2": ("serif.woff2", "font/woff2")}


class Job:
    """The town that is being calculated, or was calculated last."""

    def __init__(self):
        self.lock = threading.Lock()
        self.state = {"running": False}

    def start(self, town):
        with self.lock:
            if self.state["running"]:
                return False
            self.state = {"running": True, "slug": town["slug"], "name": town["name"], "step": 1, "steps": len(city.STEPS),
                          "since": time.time(), "log": [], "failed": False}
        threading.Thread(target=self.follow, args=(town,), daemon=True).start()
        return True

    def follow(self, town):
        process = subprocess.Popen([sys.executable, "-u", "-m", "lampion.city", town["name"]], cwd=ROOT, env=city.sumo_environment(),
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        for line in process.stdout:
            found = re.match(r"STEP (\d+)/", line)
            if found:
                self.state["step"] = int(found[1])
            elif line.strip():
                self.state["log"] = [*self.state["log"], line.rstrip()][-8:]
        self.state["failed"] = process.wait() != 0
        self.state["running"] = False


JOB = Job()


def ready_file(slug):
    return ROOT / "outputs" / slug / "app.json"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self, body, kind="application/json", status=200, download=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + ("" if kind == "application/json" else "; charset=utf-8"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(body)

    def is_local(self):
        """Other web pages open in the same browser must not be able to use this server."""
        here = f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in here and origin in (None, *(f"http://{h}" for h in here))

    def town(self, slug):
        return next((t for t in city.town_list() if t["slug"] == slug), None)

    def do_GET(self):
        path = self.path.split("?")[0]
        if not self.is_local():
            return self.answer({"error": "not allowed"}, status=403)
        if path in PAGES:
            file, kind = PAGES[path]
            return self.answer((WEB / file).read_bytes(), kind)
        if path == "/api/towns":
            return self.answer([{"name": t["name"], "slug": t["slug"], "residents": t["residents"], "ready": ready_file(t["slug"]).exists()}
                                for t in city.town_list()])
        if path == "/api/country":
            return self.answer(city.country_map())
        if path == "/api/job":
            state = JOB.state
            return self.answer({**state, "seconds": round(time.time() - state["since"]) if "since" in state else 0})
        kind, _, slug = path.removeprefix("/api/").partition("/")
        if kind in ("town", "plans") and self.town(slug) and ready_file(slug).exists():
            if kind == "town":
                return self.answer(ready_file(slug).read_bytes())
            return self.answer((ROOT / "outputs" / slug / "signals" / "plans.add.xml").read_bytes(), "application/xml",
                               download=f"{slug}-plans.add.xml")
        self.answer({"error": "not found"}, status=404)

    def do_POST(self):
        if not self.is_local() or self.headers.get("Content-Type") != "application/json":
            return self.answer({"error": "not allowed"}, status=403)
        try:
            wish = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except ValueError:
            return self.answer({"error": "bad request"}, status=400)
        town = self.town(wish.get("slug"))
        if not town:
            return self.answer({"error": "not found"}, status=404)
        if self.path == "/api/run":
            return self.answer({"started": JOB.start(town)})
        if self.path == "/api/watch" and wish.get("hour") in city.HOURS and wish.get("plan") in ("ordinary", "new"):
            import sumo

            file = ROOT / "outputs" / town["slug"] / "signals" / f"watch_{wish['hour']}_{wish['plan']}.sumocfg"
            if file.exists():
                subprocess.Popen([str(Path(sumo.SUMO_HOME) / "bin" / "sumo-gui"), "-c", str(file)])
                return self.answer({"started": True})
        self.answer({"error": "not found"}, status=404)


def main():
    parser = argparse.ArgumentParser(description="Open the Lampion web app.")
    parser.add_argument("--port", type=int, default=8421)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    print("preparing the list of towns...", flush=True)
    city.get_sources()
    city.country_map()
    ThreadingHTTPServer.request_queue_size = 64  # with 5, the default, a busy computer refuses some of the browser's requests
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Lampion is running: http://127.0.0.1:{args.port}  (Ctrl+C stops it)", flush=True)
    if not args.no_browser:
        webbrowser.open(f"http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
