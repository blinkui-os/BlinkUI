#!/usr/bin/env python3
"""BlinkUI collections: builds curated game lists (Best Of, Genre, Franchise) for the games on your card.

Lists come from the free SMDB files of the Hardware Target Game Database
(https://github.com/frederic-mahe/Hardware-Target-Game-Database, folder "EverDrive Pack SMDBs").
Download that folder, then point this script at it and at your card. Each list only gets the games you
actually have, matched by file checksum first and then by title, whichever regional folder they are in.

Writes Collections/<System>/<Best Of|Genre|Franchise>/<List>.txt on the card (a collection file is just one
game path per line, e.g. /Roms/Sega Mega Drive (MD)/Sonic the Hedgehog (Europe).zip). Lists with fewer than
--min games (default 5) are skipped. Your own collections are never changed or deleted.

Usage:
  blinkui-collections.py SMDB_FOLDER /path/to/GAMES            # dry run: how many lists per system
  blinkui-collections.py SMDB_FOLDER /path/to/GAMES --write
  options: --min N, --missing FILE (report of list entries you do not have)
"""
import collections, difflib, hashlib, json, os, re, sys, zipfile

SMDBS = {  # SMDB file -> (system name used for the Collections folder, folder tags it covers)
    "Mega EverDrive SMDB.txt": ("Mega Drive", ["MD"]),
    "Master EverDrive SMDB.txt": ("Master System", ["SMS"]),
    "EverDrive GG SMDB.txt": ("Game Gear", ["GG"]),
    "EverDrive GB SMDB.txt": ("Game Boy", ["GB", "GBC", "SGB"]),
    "EverDrive GBA SMDB.txt": ("Game Boy Advance", ["GBA", "MGBA"]),
    "EverDrive N8 & PowerPak SMDB.txt": ("NES", ["FC"]),
    "Super EverDrive & SD2SNES SMDB.txt": ("SNES", ["SFC", "SUPA"]),
    "Turbo EverDrive & Super SD System 3 SMDB.txt": ("PC Engine", ["PCE"]),
    "Virtual Boy SMDB.txt": ("Virtual Boy", ["VB"]),
    "NGPC RetroHQ SMDB.txt": ("Neo Geo Pocket", ["NGP", "NGPC"]),
}
CATS = {"Best-Of Lists": "Best Of", "Genre": "Genre", "Franchise": "Franchise"}
ALIASES = {"genesis": "MD", "megadrive": "MD", "md": "MD", "mastersystem": "SMS", "sms": "SMS", "gamegear": "GG",
           "gg": "GG", "gb": "GB", "gbc": "GBC", "gba": "GBA", "nes": "FC", "famicom": "FC", "fc": "FC", "snes": "SFC",
           "sfc": "SFC", "pcengine": "PCE", "pce": "PCE", "tg16": "PCE", "virtualboy": "VB", "vb": "VB",
           "ngp": "NGP", "ngpc": "NGPC"}
MARK = "# made by blinkui-collections\n"  # first line of every list we write (MinUI skips lines it can't find)


def norm(n, rank=False):
    n = os.path.splitext(n)[0]
    if rank:
        n = re.sub(r"^\d{1,3}\.?\s+", "", n)
    n = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", n).strip().lower()
    n = re.sub(r"^(the|a)\s+|,\s*(the|a)$", "", n)
    n = re.sub(r"\band\b", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def safe(n):
    n = re.sub(r"\s*[(\[]([^)\]]*)[)\]]", lambda m: " - " + m.group(1), n)  # MinUI hides "(...)" in names
    return re.sub(r'[<>:"/\\|?*]', "-", n).strip(" .-")


def folder_tag(name):
    m = re.search(r"\(([^()]+)\)\s*$", name)
    return m.group(1).upper() if m else ALIASES.get(name.lower())


def file_sha1(fp):
    """sha1 of the game data: of the single file inside a .zip, else of the file"""
    if fp.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(fp) as z:
                names = [i for i in z.infolist() if not i.is_dir()]
                if len(names) == 1:
                    return hashlib.sha1(z.read(names[0])).hexdigest()
        except (zipfile.BadZipFile, OSError):
            return None
        return None
    with open(fp, "rb") as fh:
        return hashlib.sha1(fh.read()).hexdigest()


def index_card(roms, cache_path):
    """per tag: title index {norm: [(folder, file)]} and checksum index {sha1: [(folder, file)]}"""
    old = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
    new, titles, sums = {}, collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(list)
    for folder in sorted(os.listdir(roms)):
        d, tag = os.path.join(roms, folder), folder_tag(folder)
        if not tag or not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            fp = os.path.join(d, f)
            if f.startswith(".") or f == "map.txt" or not os.path.isfile(fp) or os.path.getsize(fp) > 64 << 20:
                continue
            titles[tag][norm(f)].append((folder, f))
            st = os.stat(fp)
            key, sig = f"{folder}/{f}", f"{st.st_size}:{int(st.st_mtime)}"
            sha = old[key][1] if key in old and old[key][0] == sig else file_sha1(fp)
            new[key] = [sig, sha]
            if sha:
                sums[sha].append((folder, f))
    json.dump(new, open(cache_path, "w"))
    return titles, sums


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(args) < 2:
        sys.exit(__doc__)
    smdb, card = args[0], args[1]
    opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    write, mn = "--write" in sys.argv, int(opt("--min", 5))
    roms = os.path.join(card, "Roms")
    if not os.path.isdir(roms):
        sys.exit(f"no Roms folder in {card}")
    titles, sums = index_card(roms, os.path.join(card, ".blinkui-collections-cache.json"))
    out, miss = {}, []
    for fn, (system, tags) in SMDBS.items():
        p = os.path.join(smdb, fn)
        if not os.path.exists(p):
            continue
        for line in open(p, encoding="utf8", errors="replace"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 2:
                continue
            q = parts[1].split("/")
            gi = next((i for i, c in enumerate(q) if "Game Series Collections" in c), None)
            if gi is None or len(q) < gi + 3 or q[gi + 1] not in CATS:
                continue
            cat, lst, f = CATS[q[gi + 1]], q[gi + 2], q[-1]
            m = re.match(r"(\d{1,3})\.?\s", f)
            rank = int(m.group(1)) if m else None
            hit = None
            sha = parts[2].lower() if len(parts) > 2 else ""
            cands = [h for h in sums.get(sha, []) if folder_tag(h[0]) in tags]
            if cands:
                hit = sorted(cands, key=lambda x: (len(x[1]), x[1]))[0]
            else:
                for tag in tags:
                    for name in [f] + (f.split(" ~ ") if " ~ " in f else []):
                        h = titles[tag].get(norm(name, True))
                        if h:
                            hit = sorted(h, key=lambda x: (len(x[1]), x[1]))[0]
                            break
                    if hit:
                        break
            if not hit:
                miss.append((system, cat, lst, f))
                continue
            out.setdefault((system, cat, lst), {})[hit[1]] = (rank, f"/Roms/{hit[0]}/{hit[1]}")
    keep = {k: v for k, v in out.items() if len(v) >= mn}
    for (s, c), n in sorted(collections.Counter((k[0], k[1]) for k in keep).items()):
        print(f"{s:18} {c:10} {n:4} lists")
    print(f"total {len(keep)} lists (skipped {len(out) - len(keep)} with under {mn} of your games)")
    if opt("--missing"):
        with open(opt("--missing"), "w", encoding="utf8") as fh:
            fh.write("system\tcategory\tlist\tentry\n" + "".join("\t".join(r) + "\n" for r in sorted(miss)))
        print("missing report:", opt("--missing"))
    if not write:
        print("dry run: nothing written (add --write)")
        return
    root, written, kept = os.path.join(card, "Collections"), 0, 0
    for (s, c, lst), g in keep.items():
        d = os.path.join(root, s, c)
        os.makedirs(d, exist_ok=True)
        fp = os.path.join(d, safe(lst) + ".txt")
        if os.path.exists(fp) and not open(fp, encoding="utf8", errors="replace").read().startswith(MARK):
            kept += 1  # a list of the user's own with the same name: leave it
            continue
        ranked = all(v[0] is not None for v in g.values())
        ks = sorted(g, key=(lambda k: g[k][0]) if ranked else str.lower)
        with open(fp, "w", encoding="utf8") as fh:
            fh.write(MARK + "\n".join(g[k][1] for k in ks) + "\n")
        written += 1
    print(f"wrote {written} lists to {root}" + (f", left {kept} of your own alone" if kept else ""))


if __name__ == "__main__":
    main()
