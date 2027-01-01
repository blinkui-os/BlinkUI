#!/usr/bin/env python3
"""BlinkUI Companion: checks and sets up a BlinkUI card from your PC.

Run it (double-click a Start file, or `python3 blinkui_companion.py`): it serves a page on this PC only
(http://127.0.0.1) and opens it in your browser. Nothing is sent anywhere except the game-info and update
lookups you start yourself. Needs Python 3.8+, nothing else to install.

Options: --card PATH (use this folder as the card), --port N, --no-browser.
"""
import argparse, ctypes, json, os, secrets, shutil, string, sys, threading, time, webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cardcheck  # noqa: E402
import gameinfo_job  # noqa: E402
import collections_job  # noqa: E402
import sets_check  # noqa: E402
import update_card  # noqa: E402

CONF_DIR = os.path.join(os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config"), "blinkui-companion")
CONF = os.path.join(CONF_DIR, "settings.json")


def load_conf():
    try:
        with open(CONF, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_conf(c):
    os.makedirs(CONF_DIR, exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        json.dump(c, f, indent=1)
    try:
        os.chmod(CONF, 0o600)
    except OSError:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
DOCS = next((d for d in (os.path.join(HERE, "docs"), os.path.join(HERE, "..", "..", "docs")) if os.path.isdir(d)), None)
VERSION = "0.1.0-dev"
TOKEN = secrets.token_urlsafe(18)  # the page gets it in its URL; API calls without it are refused
STATE = {"card": None, "port": 0, "last_seen": time.time(), "fixes": {}, "job": None, "coll": None, "sets": None, "backup": None, "upd": {}}


# ---------- finding the card ----------
def mount_points():
    """Every mounted drive/folder worth looking at, per OS."""
    if os.name == "nt":
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        return [f"{c}:\\" for i, c in enumerate(string.ascii_uppercase) if mask >> i & 1 and c not in "AB"]
    if sys.platform == "darwin":
        return [os.path.join("/Volumes", v) for v in sorted(os.listdir("/Volumes"))] if os.path.isdir("/Volumes") else []
    out = []
    try:
        with open("/proc/mounts", encoding="utf-8", errors="replace") as f:
            for line in f:
                p = line.split()[1].replace("\\040", " ")
                if p.startswith(("/media/", "/run/media/", "/mnt/")) or p == "/mnt":
                    out.append(p)
    except OSError:
        pass
    return out


def card_info(path):
    """Describe a folder if it looks like a BlinkUI (or other MinUI) GAMES drive, else None."""
    vfile = os.path.join(path, ".system", "version.txt")
    has_roms = os.path.isdir(os.path.join(path, "Roms"))
    version = None
    try:
        with open(vfile, encoding="utf-8", errors="replace") as f:
            version = f.readline().strip()
    except OSError:
        if not has_roms:
            return None
    try:
        du = shutil.disk_usage(path)
        free, total = du.free, du.total
    except OSError:
        free = total = 0
    blink = bool(version and version.startswith("BlinkUI"))
    return {"path": path, "version": version or "unknown", "blinkui": blink, "has_roms": has_roms,
            "free": free, "total": total}


def find_cards():
    seen, cards = set(), []
    for p in mount_points():
        if p in seen:
            continue
        seen.add(p)
        try:
            c = card_info(p)
        except OSError:  # empty card reader slot, permission...
            c = None
        if c:
            cards.append(c)
    cards.sort(key=lambda c: (not c["blinkui"], c["path"]))
    return cards


# ---------- API ----------
def api_get(path, q):
    if path == "/api/hello":
        return {"app": "BlinkUI Companion", "version": VERSION, "card": STATE["card"], "os": sys.platform}
    if path == "/api/cards":
        return {"cards": find_cards(), "card": STATE["card"]}
    if path == "/api/check":
        if not STATE["card"]:
            raise LookupError("no card chosen")
        report, STATE["fixes"] = cardcheck.check(STATE["card"]["path"])
        return report
    if path == "/api/info/coverage":
        if not STATE["card"]:
            raise LookupError("no card chosen")
        c = load_conf()
        return {"coverage": gameinfo_job.coverage(STATE["card"]["path"]), "ss_enabled": gameinfo_job.ss_enabled(),
                "saved": {"ss_user": c.get("ss", {}).get("user", ""), "ss_pass": bool(c.get("ss", {}).get("password")),
                          "romm_url": c.get("romm", {}).get("url", ""), "romm_user": c.get("romm", {}).get("user", ""),
                          "romm_secret": bool(c.get("romm", {}).get("password") or c.get("romm", {}).get("token"))}}
    if path == "/api/sets/status":
        j = STATE["sets"]
        return j.state if j else {"phase": "idle"}
    if path == "/api/info/status":
        j = STATE["job"]
        return j.state if j else {"phase": "idle"}
    if path.startswith("/api/info/art/"):
        j = STATE["job"]
        data = j.art_bytes(int(path.rsplit("/", 1)[1])) if j else None
        if not data:
            raise LookupError("no picture")
        return data
    if path == "/api/coll/sources":
        srcs, errors = collections_job.load_sources(CONF_DIR)
        return {"sources": [collections_job.summary(x) for x in srcs], "errors": errors,
                "user_dir": os.path.join(CONF_DIR, "sources"),
                "ours": collections_job.ours_on_card(STATE["card"]["path"]) if STATE["card"] else 0}
    if path == "/api/update/info":
        if not STATE["card"]:
            raise LookupError("no card chosen")
        out = {"card_version": STATE["card"]["version"], "backup": STATE["backup"],
               "backup_root": os.path.join(os.path.expanduser("~"), "Documents" if os.path.isdir(os.path.join(os.path.expanduser("~"), "Documents")) else ""),
               "check": bool(update_card.RELEASE_REPO)}
        try:
            out["disk"] = update_card.find_disk(STATE["card"]["path"])
        except Exception as e:
            out["disk_error"] = str(e)
        if update_card.RELEASE_REPO:
            try:
                out["latest"] = update_card.latest_release()
                out["newer"] = update_card.version_tuple(out["latest"]["tag"]) > update_card.version_tuple(STATE["card"]["version"])
            except Exception as e:
                out["latest_error"] = str(e)
        return out
    if path == "/api/update/status":
        u = STATE["upd"]
        if u.get("pf") and os.path.exists(u["pf"]):
            try:
                with open(u["pf"]) as f:
                    u["state"] = json.load(f)
            except (OSError, ValueError):
                pass
        return u.get("state") or {"phase": "idle"}
    if path == "/api/docs":
        return {"docs": sorted(n[:-3] for n in os.listdir(DOCS) if n.endswith(".md")) if DOCS else []}
    if path.startswith("/api/doc/"):
        name = os.path.basename(unquote(path[len("/api/doc/"):]))
        fp = os.path.join(DOCS or "", name + ".md")
        if not DOCS or not os.path.isfile(fp):
            raise LookupError("no such page")
        with open(fp, encoding="utf-8") as f:
            return {"name": name, "text": f.read()}
    raise LookupError("unknown")


def api_post(path, body):
    if path == "/api/card":
        p = (body.get("path") or "").strip()
        info = card_info(p) if p and os.path.isdir(p) else None
        if not info:
            return {"ok": False, "error": "That folder is not a BlinkUI card (no Roms folder or .system/version.txt)."}
        STATE["card"] = info
        return {"ok": True, "card": info}
    if path == "/api/fix":
        fid = body.get("id") or ""
        fix = (STATE["sets"].fixes if fid.startswith("s") and STATE["sets"] else STATE["fixes"]).pop(fid, None)
        if not fix or not STATE["card"]:
            return {"ok": False, "error": "That fix is out of date: check the card again."}
        try:
            return {"ok": True, "done": cardcheck.apply_fix(STATE["card"]["path"], fix)}
        except (OSError, ValueError) as e:
            return {"ok": False, "error": str(e)}
    if path == "/api/info/start":
        if not STATE["card"]:
            return {"ok": False, "error": "Choose a card first."}
        if STATE["job"] and STATE["job"].state["phase"] == "finding":
            return {"ok": False, "error": "Already looking: wait for it to finish."}
        src, opts = body.get("source"), dict(body.get("opts") or {})
        conf, key = load_conf(), {"screenscraper": "ss", "romm": "romm"}.get(src)
        if key:
            saved = conf.get(key, {})
            for k in ("password", "token"):  # empty box = use the saved one
                if not opts.get(k) and saved.get(k):
                    opts[k] = saved[k]
            if body.get("remember"):
                conf[key] = {k: v for k, v in opts.items() if v}
                save_conf(conf)
        STATE["job"] = gameinfo_job.Job(STATE["card"]["path"], src, opts, bool(body.get("force")))
        return {"ok": True}
    if path == "/api/sets/start":
        if not STATE["card"]:
            return {"ok": False, "error": "Choose a card first."}
        STATE["sets"] = sets_check.SetsJob(STATE["card"]["path"])
        return {"ok": True}
    if path == "/api/info/write":
        j = STATE["job"]
        if not j or j.state["phase"] != "ready":
            return {"ok": False, "error": "Nothing to write yet."}
        return {"ok": True, "arts": j.write_texts()}
    if path == "/api/coll/plan":
        if not STATE["card"]:
            return {"ok": False, "error": "Choose a card first."}
        srcs, _ = collections_job.load_sources(CONF_DIR)
        lists = collections_job.plan(STATE["card"]["path"], srcs, set(body.get("chosen") or []), bool(body.get("mature")))
        STATE["coll"] = lists
        by = {}
        for L in lists:
            k = f"{L['system']} / {L['path'].split('/')[0]}"
            b = by.setdefault(k, {"lists": 0, "games": set()})
            b["lists"] += 1
            b["games"] |= {(g["folder"], g["file"]) for g in L["games"]}
        return {"ok": True, "total": len(lists),
                "groups": sorted(([k, v["lists"], len(v["games"])] for k, v in by.items()), key=lambda x: x[0])}
    if path == "/api/coll/write":
        if not STATE["card"] or STATE["coll"] is None:
            return {"ok": False, "error": "Nothing planned yet."}
        removed = collections_job.remove_ours(STATE["card"]["path"])
        written, kept = collections_job.write(STATE["card"]["path"], STATE["coll"])
        STATE["coll"] = None
        return {"ok": True, "written": written, "kept": kept, "removed": removed}
    if path == "/api/coll/remove":
        if not STATE["card"]:
            return {"ok": False, "error": "Choose a card first."}
        return {"ok": True, "removed": collections_job.remove_ours(STATE["card"]["path"])}
    if path == "/api/coll/open-folder":
        d = os.path.join(CONF_DIR, "sources")
        os.makedirs(d, exist_ok=True)
        if os.name == "nt":
            os.startfile(d)
        else:
            import subprocess
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", d])
        return {"ok": True}
    if path == "/api/update/backup":
        if not STATE["card"]:
            return {"ok": False, "error": "Choose a card first."}
        root = body.get("dest") or os.path.expanduser("~")
        dest, n = update_card.backup(STATE["card"]["path"], root)
        STATE["backup"] = {"dest": dest, "files": n, "card": STATE["card"]["path"]}
        return {"ok": True, **STATE["backup"]}
    if path == "/api/update/start":
        card = STATE["card"]
        if not card:
            return {"ok": False, "error": "Choose a card first."}
        if not STATE["backup"] or STATE["backup"]["card"] != card["path"]:
            return {"ok": False, "error": "Back up first (step 1)."}
        img = (body.get("image") or "").strip().strip('"')
        if not os.path.isfile(img):
            return {"ok": False, "error": "Choose the new BlinkUI image file (.img or .img.xz)."}
        disk = update_card.find_disk(card["path"])
        if disk["device"] != body.get("device"):
            return {"ok": False, "error": "The card's disk changed since the page was drawn: check again."}
        if disk.get("system"):
            return {"ok": False, "error": "That disk also holds this computer's system, so it is not the SD card: refusing."}
        if disk["size"] > 1 << 40:
            return {"ok": False, "error": "That disk is bigger than 1 TB, so it is not an SD card: refusing."}

        def go():
            STATE["upd"] = {"state": {"phase": "preparing", "note": "Checking the image file..."}}
            try:
                plain, _ = update_card.prepare_image(img)
                STATE["upd"] = {"pf": update_card.start_elevated_write(disk, plain)}
            except Exception as e:
                STATE["upd"] = {"state": {"phase": "error", "error": str(e)}}
        threading.Thread(target=go, daemon=True).start()
        return {"ok": True}
    if path == "/api/bye":
        threading.Timer(0.3, lambda: os._exit(0)).start()
        return {"ok": True}
    raise LookupError("unknown")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WEB, **kw)

    def log_message(self, fmt, *args):  # keep the window quiet
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _host_ok(self):  # blocks other websites reaching us through a DNS trick
        return self.headers.get("Host", "") in (f"127.0.0.1:{STATE['port']}", f"localhost:{STATE['port']}")

    def _json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _api(self, method):
        if not self._host_ok() or self.headers.get("X-Token") != TOKEN:
            return self._json(403, {"error": "forbidden"})
        STATE["last_seen"] = time.time()
        u = urlparse(self.path)
        try:
            if method == "GET":
                r = api_get(u.path, parse_qs(u.query))
                if isinstance(r, bytes):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(r)))
                    self.end_headers()
                    return self.wfile.write(r)
                return self._json(200, r)
            n = int(self.headers.get("Content-Length") or 0)
            if u.path.startswith("/api/info/art/"):
                j = STATE["job"]
                if not j:
                    raise LookupError("no job")
                j.save_png(int(u.path.rsplit("/", 1)[1]), self.rfile.read(n))
                return self._json(200, {"ok": True})
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            return self._json(200, api_post(u.path, body))
        except LookupError as e:
            return self._json(404, {"error": str(e)})
        except Exception as e:  # show the problem in the page, not a dead request
            return self._json(500, {"error": f"{type(e).__name__}: {e}"})

    def do_GET(self):
        if not self._host_ok():
            return self._json(403, {"error": "forbidden"})
        if self.path.startswith("/api/"):
            return self._api("GET")
        return super().do_GET()

    def do_POST(self):
        return self._api("POST")


def main():
    ap = argparse.ArgumentParser(description="BlinkUI Companion")
    ap.add_argument("--card")
    ap.add_argument("--port", type=int, default=8771)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if a.card:
        STATE["card"] = card_info(a.card)
        if not STATE["card"]:
            sys.exit(f"{a.card} is not a BlinkUI card")
    elif len([c for c in find_cards() if c["blinkui"]]) == 1:
        STATE["card"] = next(c for c in find_cards() if c["blinkui"])
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    except OSError:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # port busy: take any free one
    STATE["port"] = srv.server_address[1]
    url = f"http://127.0.0.1:{STATE['port']}/#t={TOKEN}"
    print("BlinkUI Companion is running. If your browser did not open, go to:\n  " + url)
    print("Close this window (or press Ctrl+C) to stop it.", flush=True)
    if not a.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
