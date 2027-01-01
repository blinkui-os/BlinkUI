#!/usr/bin/env python3
"""BlinkUI game info: writes the picture + details the SELECT info screen shows, for the games on your card.

For each game it writes, inside the game's system folder:
  .media/<game>.png   box art (or a screenshot), fitted to 280x400, 256 colours
  .media/<game>.txt   title=, year=, maker=, genre=, players=, about=   (one per line, UTF-8)
<game> = the file name without its extension (for a multi-disc folder: the folder name).
You can also make these two files by hand, or with any other tool: the device only reads them.

Sources (pick one):
  libretro   DEFAULT, no account needed: free libretro database (year, maker, genre, players) + libretro
             thumbnails (box art), matched by checksum or No-Intro/Redump name. Needs internet; descriptions for PlayStation + PSP only.
  gamelist   gamelist.xml files you already have from Skraper, ES-DE, Batocera, EmulationStation:
             one in each Roms/<system> folder (default), or ES-DE's own folders with --esde ~/ES-DE
  romm       your own RomM server: --romm https://romm.example --user NAME, password in env ROMM_PASSWORD
             (or an API token in env ROMM_TOKEN)

Usage:
  blinkui-gameinfo.py libretro /path/to/GAMES                  # dry run: shows what it would find
  blinkui-gameinfo.py libretro /path/to/GAMES --apply
  blinkui-gameinfo.py gamelist /path/to/GAMES
  blinkui-gameinfo.py gamelist /path/to/GAMES --apply
  blinkui-gameinfo.py gamelist /path/to/GAMES --esde ~/ES-DE --apply
  ROMM_PASSWORD=... blinkui-gameinfo.py romm /path/to/GAMES --romm http://192.168.1.5:8080 --user me --apply
Needs Python 3.8+ and Pillow (pip install pillow). Never changes or deletes your games.
"""
import argparse, base64, io, json, os, re, sys, unicodedata, urllib.request, urllib.parse, zipfile, zlib
import xml.etree.ElementTree as ET
from collections import defaultdict

ART_W, ART_H = 280, 400
SKIP_EXT = {".txt", ".png", ".jpg", ".srm", ".sav", ".state", ".dat", ".xml", ".pdf", ".cfg"}
DISC_EXT = {".m3u", ".cue", ".chd", ".iso", ".pbp", ".gdi", ".cdi", ".cso"}
# folder tag -> ES-DE/RomM system names to look in (first = preferred)
TAG_SYSTEMS = {
    "FC": ["nes", "famicom", "fds"], "SFC": ["snes", "sfc"], "SUPA": ["snes", "sfc"], "GB": ["gb"], "GBC": ["gbc"],
    "GBA": ["gba"], "MGBA": ["gba"], "SGB": ["gb"], "VB": ["virtualboy"], "PKM": ["pokemini"], "N64": ["n64"],
    "SMS": ["mastersystem", "sg-1000", "sg1000", "markiii"], "GG": ["gamegear"], "MD": ["megadrive", "genesis"],
    "SEGACD": ["megacd", "segacd"], "32X": ["sega32x", "32x"], "DC": ["dreamcast"], "NAOMI": ["naomi", "arcade"],
    "AW": ["atomiswave", "arcade"], "PCE": ["pcengine", "tg16"], "PCECD": ["pcenginecd", "tg-cd"],
    "PS": ["psx"], "PSP": ["psp"], "NG": ["neogeo", "arcade"], "NGP": ["ngp"], "NGPC": ["ngpc"],
    "MAME": ["mame", "arcade"], "FBN": ["fbneo", "arcade"], "CPS1": ["cps1", "arcade"], "CPS2": ["cps2", "arcade"],
    "CPS3": ["cps3", "arcade"], "AMIGA": ["amiga"], "P8": ["pico8"],
}
ALIASES = {"genesis": "MD", "megadrive": "MD", "md": "MD", "nes": "FC", "famicom": "FC", "fc": "FC", "fds": "FC",
           "snes": "SFC", "sfc": "SFC", "gb": "GB", "gbc": "GBC", "gba": "GBA", "psx": "PS", "ps1": "PS", "ps": "PS",
           "psp": "PSP", "n64": "N64", "pcengine": "PCE", "tg16": "PCE", "pce": "PCE", "mastersystem": "SMS",
           "gamegear": "GG", "segacd": "SEGACD", "megacd": "SEGACD", "dreamcast": "DC", "neogeo": "NG", "amiga": "AMIGA"}


def norm_title(s):
    s = re.sub(r"\s*[\(\[].*?[\)\]]", "", s)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"^the\s+|,\s*the\b", "", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def folder_tag(sysname):
    m = re.search(r"\(([^()]+)\)\s*$", sysname)
    return m.group(1).upper() if m else ALIASES.get(sysname.lower())


def card_games(root):
    """yields (system folder path, tag, stem, keys to match)"""
    roms = os.path.join(root, "Roms")
    for sysname in sorted(os.listdir(roms)):
        sp = os.path.join(roms, sysname)
        tag = folder_tag(sysname)
        if sysname.startswith(".") or not os.path.isdir(sp) or not tag:
            continue
        for name in sorted(os.listdir(sp)):
            p = os.path.join(sp, name)
            if name.startswith(".") or name in ("map.txt", "media", "images", "Imgs"):
                continue
            if os.path.isdir(p):
                inner = [os.path.splitext(i)[0] for i in os.listdir(p) if os.path.splitext(i)[1].lower() in DISC_EXT]
                if inner:
                    yield sp, tag, name, [name] + inner
            elif os.path.splitext(name)[1].lower() not in SKIP_EXT:
                yield sp, tag, os.path.splitext(name)[0], [os.path.splitext(name)[0]]


# ---- gamelist.xml source -------------------------------------------------------------------------------
def read_gamelist(xml_path, media_base):
    """{stem: info dict} from one gamelist.xml; picture paths made absolute"""
    out = {}
    try:
        root = ET.parse(xml_path).getroot()
    except (ET.ParseError, OSError) as e:
        print(f"  skipped {xml_path}: {e}", file=sys.stderr)
        return out
    for g in root.iter("game"):
        path = (g.findtext("path") or "").strip()
        if not path:
            continue
        stem = os.path.splitext(os.path.basename(path.rstrip("/")))[0]
        art = None
        for tag in ("image", "thumbnail", "boxart", "cover", "screenshot", "marquee"):
            v = (g.findtext(tag) or "").strip()
            if v:
                art = os.path.normpath(os.path.join(media_base, v)) if not os.path.isabs(v) else v
                break
        year = (g.findtext("releasedate") or "")[:4]
        out[stem.lower()] = {"title": g.findtext("name") or "", "year": year if year.isdigit() else "",
                             "maker": g.findtext("publisher") or g.findtext("developer") or "",
                             "genre": g.findtext("genre") or "", "players": g.findtext("players") or "",
                             "about": g.findtext("desc") or "", "art": art}
    return out


def esde_art(esde, system, stem):
    for kind in ("covers", "screenshots", "titlescreens", "miximages"):
        for ext in (".png", ".jpg"):
            p = os.path.join(esde, "downloaded_media", system, kind, stem + ext)
            if os.path.exists(p):
                return p
    return None


def gamelist_source(root, esde):
    cache = {}

    def lookup(sp, tag, keys):
        if esde:
            for system in TAG_SYSTEMS.get(tag, []):
                if system not in cache:
                    x = os.path.join(esde, "gamelists", system, "gamelist.xml")
                    cache[system] = read_gamelist(x, os.path.dirname(x)) if os.path.exists(x) else {}
                for k in keys:
                    info = cache[system].get(k.lower())
                    if info:
                        if not info["art"] or not os.path.exists(info["art"]):
                            info["art"] = esde_art(esde, system, k)
                        return info
            return None
        if sp not in cache:
            x = os.path.join(sp, "gamelist.xml")
            cache[sp] = read_gamelist(x, sp) if os.path.exists(x) else {}
        for k in keys:
            if k.lower() in cache[sp]:
                return cache[sp][k.lower()]
        return None
    return lookup


# ---- RomM source ---------------------------------------------------------------------------------------
def romm_source(url, user):
    url = url.rstrip("/")
    tok, pw = os.environ.get("ROMM_TOKEN"), os.environ.get("ROMM_PASSWORD")
    if tok:
        auth = "Bearer " + tok
    elif user and pw:
        auth = "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()
    else:
        sys.exit("RomM: set env ROMM_TOKEN, or give --user and set env ROMM_PASSWORD")

    def get(path, raw=False):
        req = urllib.request.Request(url + path, headers={"Authorization": auth})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        return data if raw else json.loads(data)

    platforms = {p["id"]: p.get("fs_slug") or p.get("slug") for p in get("/api/platforms")}
    by_name, by_title = defaultdict(list), defaultdict(list)
    for pid, slug in platforms.items():
        off = 0
        while True:
            page = get(f"/api/roms?platform_id={pid}&limit=500&offset={off}")
            items = page["items"] if isinstance(page, dict) else page
            for r in items:
                r["_slug"] = slug
                for k in (r.get("fs_name_no_ext"), r.get("fs_name")):
                    if k:
                        by_name[k.lower()].append(r)
                t = norm_title(r.get("name") or r.get("fs_name_no_tags") or "")
                if t:
                    by_title[(slug, t)].append(r)
            off += len(items)
            if not items or (isinstance(page, dict) and off >= page.get("total", off)):
                break
    print(f"RomM: {sum(len(v) for v in by_name.values()) // 2} games on {len(platforms)} platforms")

    def to_info(r):
        md = r.get("metadatum") or {}
        year = ""
        if md.get("first_release_date"):
            import datetime
            try:
                year = str(datetime.datetime.fromtimestamp(md["first_release_date"] / 1000, datetime.timezone.utc).year)
            except (OverflowError, OSError, ValueError):
                pass
        art = r.get("path_cover_large") or ((r.get("merged_screenshots") or [None])[0])
        return {"title": r.get("name") or "", "year": year,
                "maker": (md.get("publishers") or md.get("developers") or md.get("companies") or [""])[0],
                "genre": ", ".join((md.get("genres") or [])[:2]), "players": md.get("player_count") or "",
                "about": r.get("summary") or "", "art_url": (url + art) if art else None}

    def lookup(sp, tag, keys):
        slugs = TAG_SYSTEMS.get(tag, [])
        for k in keys:
            c = [r for r in by_name.get(k.lower(), []) if r["_slug"] in slugs] or \
                ([r for r in by_name.get(k.lower(), [])] if "arcade" in slugs else [])
            if c:
                return to_info(c[0])
        for s in slugs:
            c = by_title.get((s, norm_title(keys[0])))
            if c:
                return to_info(c[0])
        return None
    lookup.fetch = lambda u: get(u[len(url):], raw=True)
    return lookup



# ---- libretro source (default) ------------------------------------------------------------------------
LR_SYS = {"FC": ["Nintendo - Nintendo Entertainment System", "Nintendo - Family Computer Disk System"],
          "SFC": ["Nintendo - Super Nintendo Entertainment System"], "SUPA": ["Nintendo - Super Nintendo Entertainment System"],
          "GB": ["Nintendo - Game Boy"], "SGB": ["Nintendo - Game Boy"], "GBC": ["Nintendo - Game Boy Color"],
          "GBA": ["Nintendo - Game Boy Advance"], "MGBA": ["Nintendo - Game Boy Advance"], "VB": ["Nintendo - Virtual Boy"],
          "PKM": ["Nintendo - Pokemon Mini"], "N64": ["Nintendo - Nintendo 64"],
          "SMS": ["Sega - Master System - Mark III", "Sega - SG-1000"], "GG": ["Sega - Game Gear"],
          "MD": ["Sega - Mega Drive - Genesis"], "SEGACD": ["Sega - Mega-CD - Sega CD"], "32X": ["Sega - 32X"],
          "DC": ["Sega - Dreamcast"], "PCE": ["NEC - PC Engine - TurboGrafx 16", "NEC - PC Engine SuperGrafx"],
          "PCECD": ["NEC - PC Engine CD - TurboGrafx-CD"], "PS": ["Sony - PlayStation"],
          "PSP": ["Sony - PlayStation Portable"], "NGP": ["SNK - Neo Geo Pocket"], "NGPC": ["SNK - Neo Geo Pocket Color"],
          "AMIGA": ["Commodore - Amiga"]}
ARCADE_TAGS = {"MAME", "FBN", "CPS1", "CPS2", "CPS3", "NG", "NAOMI", "AW"}
LR_DB = "https://raw.githubusercontent.com/libretro/libretro-database/master/"
LR_THUMBS = "https://thumbnails.libretro.com/"
LR_GH = "https://raw.githubusercontent.com/libretro-thumbnails/"
FIELDS = ["developer", "publisher", "genre", "releaseyear", "maxusers"]
CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", "blinkui")


def fetch(url, cache_name=None):
    """bytes of url (None if missing); cached on disk when cache_name is given"""
    cp = os.path.join(CACHE_DIR, cache_name) if cache_name else None
    if cp and os.path.exists(cp):
        return open(cp, "rb").read() or None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "blinkui-gameinfo"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        data = b"" if e.code == 404 else None
        if data is None:
            raise
    if cp:
        os.makedirs(os.path.dirname(cp), exist_ok=True)
        open(cp, "wb").write(data)
    return data or None


def parse_dat(text):
    """yields dicts for each game ( ... ) block of a clrmamepro dat"""
    for block in re.findall(r"^game \((.*?)^\)", text, re.S | re.M):
        d = {}
        for k, v in re.findall(r'^\s*(\w+) "(.*)"\s*$', block, re.M):
            d.setdefault(k, v)   # first wins: a multi-line rom ( name "x.cue" ) block must not replace the game name
        m = re.search(r"rom \(.*?\bcrc ([0-9A-Fa-f]{8})", block)
        if m:
            d["crc"] = m.group(1).upper()
        m = re.search(r"rom \( name (\S+)", block)
        if m:
            d["romname"] = m.group(1)
        yield d


def game_crc(path):
    if path.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(path) as z:
                files = [i for i in z.infolist() if not i.is_dir()]
                return "%08X" % files[0].CRC if len(files) == 1 else None
        except (zipfile.BadZipFile, OSError):
            return None
    if os.path.getsize(path) > 64 << 20:
        return None
    with open(path, "rb") as fh:
        return "%08X" % (zlib.crc32(fh.read()) & 0xFFFFFFFF)


def thumb_name(name):
    return re.sub(r'[&*/:`<>?\\|"]', "_", name)


def libretro_source(root):
    by_crc, by_name, arcade = {}, {}, {}
    loaded = set()

    def load_system(system):
        if system in loaded:
            return
        loaded.add(system)
        q = urllib.parse.quote(system)
        # one file per field, plus (PlayStation, PSP, PS2) one combined file that also has a description
        # last: the full Redump disc list (names only), so disc games missing from the lists above still get
        # their title and box art
        for field in FIELDS + ["*", "redump"]:
            path = f"metadat/{q}.dat" if field == "*" else f"metadat/{field}/{q}.dat"
            raw = fetch(LR_DB + path, path.replace(q, system))
            for g in parse_dat(raw.decode("utf-8", "replace") if raw else ""):
                name = g.get("comment") or g.get("name") or ""
                info = by_crc.get((system, g.get("crc"))) or by_name.get((system, name.lower())) or {"name": name, "system": system}
                for f in (FIELDS + ["description"] if field == "*" else [] if field == "redump" else [field]):
                    v = g.get(f) or (g.get("users") if f == "maxusers" else None)
                    if v and not info.get(f):
                        info[f] = v
                if g.get("crc"):
                    by_crc[(system, g["crc"])] = info
                if name:
                    by_name[(system, name.lower())] = info

    def load_arcade():
        if arcade:
            return
        for path in ("metadat/fbneo-split/FBNeo - Arcade Games.dat", "metadat/mame-nonmerged/MAME 2003-Plus.dat"):
            raw = fetch(LR_DB + urllib.parse.quote(path), path)
            for g in parse_dat(raw.decode("utf-8", "replace") if raw else ""):
                rn = (g.get("romname") or "").lower()
                if rn.endswith(".zip"):
                    arcade.setdefault(rn[:-4], {"name": g.get("name", ""), "releaseyear": g.get("releaseyear") or g.get("year", ""),
                                                "publisher": g.get("publisher") or g.get("manufacturer") or g.get("developer", ""),
                                                "system": "MAME"})
        arcade.setdefault("", {})

    def to_info(i, stem=None):
        title = re.sub(r"\s*\([^)]*\)", "", i.get("name", "")).strip()
        # names to try: the card's own file name first (No-Intro/Redump file names are what the thumbnail
        # sets use, e.g. "Mario Kart - Super Circuit", where the database says "Mario Kart: Super Circuit"),
        # then the database name. Hosts: thumbnails.libretro.com, then the GitHub copy (the website lacks some)
        names = list(dict.fromkeys(n for n in (stem if stem and i.get("system") != "MAME" else None, i.get("name")) if n))
        sysq = urllib.parse.quote(i["system"]) if i.get("system") else ""
        repo = urllib.parse.quote(i.get("system", "").replace(" ", "_"))
        thumbs = []
        for kind in ("Named_Boxarts", "Named_Snaps", "Named_Titles"):
            for n in names:
                f = urllib.parse.quote(thumb_name(n), safe="()")
                thumbs += [f"{LR_THUMBS}{sysq}/{kind}/{f}.png", f"{LR_GH}{repo}/master/{kind}/{f}.png"]
        return {"title": title, "year": i.get("releaseyear", ""), "maker": i.get("publisher") or i.get("developer", ""),
                "genre": i.get("genre", ""), "players": i.get("maxusers", ""), "about": i.get("description", ""),
                "art_urls": thumbs if names else []}

    def lookup(sp, tag, keys):
        if tag in ARCADE_TAGS:
            load_arcade()
            i = arcade.get(keys[0].lower())
            return to_info(i, keys[0]) if i else None
        systems = LR_SYS.get(tag, [])
        for system in systems:
            load_system(system)
        # checksum first (single-file games), then the No-Intro/Redump name
        for f in os.listdir(sp):
            if os.path.splitext(f)[0] == keys[0] and os.path.isfile(os.path.join(sp, f)):
                crc = game_crc(os.path.join(sp, f))
                for system in systems:
                    if crc and (system, crc) in by_crc:
                        return to_info(by_crc[(system, crc)], keys[0])
                break
        for k in keys:
            for system in systems:
                if (system, k.lower()) in by_name:
                    return to_info(by_name[(system, k.lower())], keys[0])
        return None
    return lookup

# ---- writing -------------------------------------------------------------------------------------------
def txt_for(info):
    about = re.sub(r"\s+", " ", info.get("about") or "").strip()
    if len(about) > 900:
        about = about[:900].rsplit(" ", 1)[0] + "..."
    d = dict(info, about=about)
    return "".join(f"{k}={str(d[k]).replace(chr(10), ' ').strip()}\n"
                   for k in ("title", "year", "maker", "genre", "players", "about") if str(d.get(k) or "").strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", choices=["libretro", "gamelist", "romm"])
    ap.add_argument("card", help="the card's GAMES folder (the one holding Roms)")
    ap.add_argument("--apply", action="store_true", help="write the files (default: dry run)")
    ap.add_argument("--force", action="store_true", help="rewrite files that are already there")
    ap.add_argument("--esde", help="ES-DE folder (holds gamelists/ and downloaded_media/)")
    ap.add_argument("--romm", help="RomM address, e.g. http://192.168.1.5:8080")
    ap.add_argument("--user", help="RomM user name (password in env ROMM_PASSWORD)")
    a = ap.parse_args()
    if not os.path.isdir(os.path.join(a.card, "Roms")):
        ap.error(f"no Roms folder in {a.card}")
    if a.source == "romm" and not a.romm:
        ap.error("romm needs --romm ADDRESS")
    lookup = {"libretro": lambda: libretro_source(a.card), "gamelist": lambda: gamelist_source(a.card, a.esde),
              "romm": lambda: romm_source(a.romm, a.user)}[a.source]()

    jobs, stats = [], defaultdict(lambda: [0, 0, 0])
    for sp, tag, stem, keys in card_games(a.card):
        info = lookup(sp, tag, keys)
        st = stats[os.path.basename(sp)]
        st[0] += 1
        if info:
            st[1] += 1
            st[2] += bool(info.get("art") or info.get("art_url") or info.get("art_urls"))
            jobs.append((sp, stem, info))
    print(f"{'system':44} {'games':>6} {'info':>6} {'art':>6}")
    for s in sorted(stats):
        print(f"{s:44} {stats[s][0]:6} {stats[s][1]:6} {stats[s][2]:6}")
    if not a.apply:
        print("dry run: nothing written (add --apply)")
        return
    try:
        from PIL import Image
    except ImportError:
        sys.exit("needs Pillow: pip install pillow")
    wrote = skipped = bad = 0
    for sp, stem, info in jobs:
        md = os.path.join(sp, ".media")
        os.makedirs(md, exist_ok=True)
        tp, pp = os.path.join(md, stem + ".txt"), os.path.join(md, stem + ".png")
        if os.path.exists(tp) and os.path.exists(pp) and not a.force:
            skipped += 1
            continue
        with open(tp, "w", encoding="utf-8") as fh:
            fh.write(txt_for(info))
        try:
            src = None
            if info.get("art") and os.path.exists(info["art"]):
                src = Image.open(info["art"])
            elif info.get("art_url"):
                src = Image.open(io.BytesIO(lookup.fetch(urllib.parse.quote(info["art_url"], safe=":/?=&"))))
            else:
                for u in info.get("art_urls") or []:
                    data = fetch(u)
                    if data:
                        src = Image.open(io.BytesIO(data))
                        break
            if src:
                im = src.convert("RGB")
                im.thumbnail((ART_W, ART_H), Image.LANCZOS)
                im.quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(pp, optimize=True)
        except Exception as e:  # a broken picture: details without art
            bad += 1
            print(f"  picture failed for {stem}: {e}", file=sys.stderr)
        wrote += 1
    print(f"wrote {wrote}, already there {skipped}, pictures failed {bad}")


if __name__ == "__main__":
    main()
