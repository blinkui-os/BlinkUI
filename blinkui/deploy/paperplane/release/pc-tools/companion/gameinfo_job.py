"""Game info for BlinkUI Companion. Reuses blinkui-gameinfo.py (libretro, gamelist, RomM routes) and adds
ScreenScraper. The helper finds info and writes the .txt files; the page turns each picture into the
280x400, 256-colour PNG (so no Pillow is needed) and sends it back to be written.
"""
import importlib.util, json, os, re, sys, threading, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cardcheck  # noqa: E402

_src = next(p for p in (os.path.join(HERE, "blinkui-gameinfo.py"), os.path.join(HERE, "..", "blinkui-gameinfo.py"))
            if os.path.isfile(p))
_spec = importlib.util.spec_from_file_location("blinkui_gameinfo", _src)
gi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gi)
gi.ALIASES.update(cardcheck.ALIASES)  # same folder names the device accepts

# ---------- ScreenScraper ----------
# BlinkUI's own developer login, given by screenscraper.fr on request. Empty = the route is switched off.
SS_DEVID, SS_DEVPASSWORD, SS_SOFTNAME = "", "", "BlinkUI-Companion"
SS_API = "https://api.screenscraper.fr/api2/jeuInfos.php"
# ScreenScraper system ids (check against systemesListe.php once the dev login is in)
SS_SYS = {"MD": 1, "SMS": 2, "FC": 3, "SFC": 4, "SUPA": 4, "GB": 9, "SGB": 9, "GBC": 10, "VB": 11, "GBA": 12,
          "MGBA": 12, "N64": 14, "32X": 19, "SEGACD": 20, "GG": 21, "DC": 23, "NGP": 25, "PCE": 31, "AW": 53,
          "NAOMI": 56, "PS": 57, "PSP": 61, "AMIGA": 64, "MAME": 75, "FBN": 75, "CPS1": 6, "CPS2": 7, "CPS3": 8,
          "NGPC": 82, "PCECD": 114, "NG": 142, "PKM": 211, "P8": 234}
LANGS = ("en", "us", "wor", "eu", "uk", "ss")


def ss_enabled():
    return bool(SS_DEVID and SS_DEVPASSWORD)


def _pick(items, key="region"):
    """Text of the entry in the most English region/language."""
    if not isinstance(items, list) or not items:
        return ""
    rank = {v: i for i, v in enumerate(LANGS)}
    best = min(items, key=lambda x: rank.get(x.get(key) or x.get("langue") or "", 99))
    return best.get("text", "")


def screenscraper_source(user, password):
    if not ss_enabled():
        raise RuntimeError("ScreenScraper is not switched on in this version yet. Use libretro for now.")
    base = {"devid": SS_DEVID, "devpassword": SS_DEVPASSWORD, "softname": SS_SOFTNAME, "output": "json",
            "ssid": user, "sspassword": password}

    def call(params):
        url = SS_API + "?" + urllib.parse.urlencode(dict(base, **params))
        req = urllib.request.Request(url, headers={"User-Agent": SS_SOFTNAME})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code == 404:  # game not known
                return None
            if e.code in (401, 403):
                raise RuntimeError("ScreenScraper refused the login: check your user name and password.")
            if e.code in (429, 430, 431):
                raise RuntimeError("ScreenScraper says today's limit is used up for your account. Try again tomorrow.")
            raise

    def lookup(sp, tag, keys):
        sysid = SS_SYS.get(tag)
        if not sysid:
            return None
        path = next((os.path.join(sp, f) for f in os.listdir(sp)
                     if os.path.splitext(f)[0] == keys[0] and os.path.isfile(os.path.join(sp, f))), None)
        params = {"systemeid": sysid, "romtype": "rom", "romnom": os.path.basename(path) if path else keys[0] + ".zip"}
        if path:
            params["romtaille"] = os.path.getsize(path)
            if tag not in gi.ARCADE_TAGS:
                crc = gi.game_crc(path)
                if crc:
                    params["crc"] = crc
        j = call(params)
        g = ((j or {}).get("response") or {}).get("jeu")
        if not g:
            return None
        genres = [_pick(x.get("noms", []), "langue") for x in g.get("genres", [])[:2]]
        medias = g.get("medias", [])
        rank = {v: i for i, v in enumerate(LANGS)}
        arts = sorted([m for m in medias if m.get("type") in ("box-2D", "ss", "sstitle")],
                      key=lambda m: ({"box-2D": 0, "ss": 1, "sstitle": 2}[m["type"]], rank.get(m.get("region", ""), 50)))
        return {"title": _pick(g.get("noms")) or keys[0], "year": (_pick(g.get("dates")) or "")[:4],
                "maker": (g.get("editeur") or {}).get("text") or (g.get("developpeur") or {}).get("text", ""),
                "genre": " / ".join(x for x in genres if x), "players": (g.get("joueurs") or {}).get("text", ""),
                "about": _pick(g.get("synopsis"), "langue"), "art_urls": [m["url"] for m in arts if m.get("url")][:3]}
    return lookup


# ---------- the job ----------
class Job:
    """Finds info for every game on the card (in a thread), then writes text + pictures on request."""

    def __init__(self, card, source, opts, force):
        self.card, self.source, self.opts, self.force = card, source, opts, force
        self.state = {"phase": "finding", "done": 0, "total": 0, "error": None, "stats": {}, "art_todo": 0}
        self.items, self.lookup = [], None
        threading.Thread(target=self._scan, daemon=True).start()

    def _make_lookup(self):
        o = self.opts
        if self.source == "libretro":
            return gi.libretro_source(self.card)
        if self.source == "gamelist":
            return gi.gamelist_source(self.card, o.get("esde") or None)
        if self.source == "romm":
            if o.get("token"):
                os.environ["ROMM_TOKEN"] = o["token"]
            else:
                os.environ.pop("ROMM_TOKEN", None)
                os.environ["ROMM_PASSWORD"] = o.get("password", "")
            if not o.get("url"):
                raise RuntimeError("Type your RomM address first.")
            return gi.romm_source(o["url"], o.get("user"))
        if self.source == "screenscraper":
            return screenscraper_source(o.get("user", ""), o.get("password", ""))
        raise RuntimeError("unknown source")

    def _scan(self):
        st = self.state
        try:
            self.lookup = self._make_lookup()
            games = list(gi.card_games(self.card))
            st["total"] = len(games)
            for sp, tag, stem, keys in games:
                s = st["stats"].setdefault(os.path.basename(sp), {"games": 0, "found": 0, "art": 0, "had": 0})
                s["games"] += 1
                had = os.path.exists(os.path.join(sp, ".media", stem + ".txt"))
                s["had"] += had
                info = None
                if self.force or not had:
                    try:
                        info = self.lookup(sp, tag, keys)
                    except RuntimeError:
                        raise
                    except Exception:  # one odd game must not stop the rest
                        info = None
                if info:
                    s["found"] += 1
                    art = bool(info.get("art") or info.get("art_url") or info.get("art_urls"))
                    s["art"] += art
                    self.items.append({"sp": sp, "stem": stem, "info": info, "art": art})
                st["done"] += 1
            st["phase"] = "ready"
        except SystemExit as e:  # the CLI module exits on bad options
            st["phase"], st["error"] = "error", str(e)
        except Exception as e:
            st["phase"], st["error"] = "error", str(e)

    def write_texts(self):
        n = 0
        for it in self.items:
            md = os.path.join(it["sp"], ".media")
            os.makedirs(md, exist_ok=True)
            with open(os.path.join(md, it["stem"] + ".txt"), "w", encoding="utf-8") as fh:
                fh.write(gi.txt_for(it["info"]))
            n += 1
        arts = [i for i, it in enumerate(self.items) if it["art"]]
        self.state.update(phase="pictures", written=n, art_todo=len(arts))
        return arts

    def art_bytes(self, i):
        """The original picture for item i (any format the browser can show), or None."""
        info = self.items[i]["info"]
        if info.get("art") and os.path.exists(info["art"]):
            with open(info["art"], "rb") as f:
                return f.read()
        if info.get("art_url"):
            return self.lookup.fetch(urllib.parse.quote(info["art_url"], safe=":/?=&"))
        for u in info.get("art_urls") or []:
            try:
                data = gi.fetch(u)
            except Exception:
                data = None
            if data:
                return data
        return None

    def save_png(self, i, data):
        if not data.startswith(b"\x89PNG"):
            raise ValueError("not a PNG")
        it = self.items[i]
        with open(os.path.join(it["sp"], ".media", it["stem"] + ".png"), "wb") as f:
            f.write(data)


def coverage(card):
    """Per system: games, and how many already have info (.txt) and a picture (.png)."""
    out = {}
    for sp, tag, stem, keys in gi.card_games(card):
        s = out.setdefault(os.path.basename(sp), {"games": 0, "info": 0, "art": 0})
        s["games"] += 1
        s["info"] += os.path.exists(os.path.join(sp, ".media", stem + ".txt"))
        s["art"] += os.path.exists(os.path.join(sp, ".media", stem + ".png"))
    return out
