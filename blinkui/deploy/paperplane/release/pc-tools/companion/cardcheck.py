"""Card check for BlinkUI Companion: folders, game files, BIOS. Read-only; fixes are planned here and only
carried out by apply_fix() when the user presses the button for that one fix.

BIOS names and md5s are read from the card's own Bios/<TAG>/README - BIOS.txt (the same text the user sees),
so this file never needs updating when the BIOS list changes.
"""
import hashlib, os, re

# tag -> (name, game file extensions). ".zip" is allowed where the emulator reads zips.
SYSTEMS = {
    "FC": ("Famicom / NES", {".nes", ".fds", ".unf", ".unif", ".zip"}),
    "SFC": ("Super Famicom / SNES", {".sfc", ".smc", ".zip"}),
    "SUPA": ("Super Famicom / SNES (accurate)", {".sfc", ".smc", ".zip"}),
    "GB": ("Game Boy", {".gb", ".zip"}), "GBC": ("Game Boy Color", {".gbc", ".gb", ".zip"}),
    "SGB": ("Super Game Boy", {".gb", ".gbc", ".zip"}),
    "GBA": ("Game Boy Advance", {".gba", ".zip"}), "MGBA": ("Game Boy Advance (mGBA)", {".gba", ".zip"}),
    "VB": ("Virtual Boy", {".vb", ".vboy", ".zip"}), "PKM": ("Pokemon Mini", {".min", ".zip"}),
    "N64": ("Nintendo 64", {".z64", ".n64", ".v64", ".zip"}),
    "SMS": ("SG-1000 / Mark III / Master System", {".sms", ".sg", ".zip"}), "GG": ("Game Gear", {".gg", ".zip"}),
    "MD": ("Mega Drive / Genesis", {".md", ".gen", ".bin", ".smd", ".zip"}),
    "SEGACD": ("Mega-CD / Sega CD", {".chd", ".cue", ".bin", ".iso", ".m3u"}),
    "32X": ("Super 32X / 32X", {".32x", ".zip"}), "DC": ("Dreamcast", {".chd", ".gdi", ".cdi", ".m3u"}),
    "NAOMI": ("NAOMI", {".zip"}), "AW": ("Atomiswave", {".zip"}),
    "PCE": ("PC Engine / TurboGrafx-16", {".pce", ".sgx", ".zip"}),
    "PCECD": ("PC Engine CD / TurboGrafx-CD", {".chd", ".cue", ".bin", ".m3u"}),
    "PS": ("PlayStation", {".chd", ".pbp", ".cue", ".bin", ".m3u", ".img"}),
    "PSP": ("PSP", {".iso", ".cso", ".chd"}),
    "NG": ("Neo Geo", {".zip"}), "NGP": ("Neo Geo Pocket", {".ngp", ".ngc", ".zip"}),
    "NGPC": ("Neo Geo Pocket Color", {".ngc", ".ngp", ".zip"}),
    "MAME": ("Arcade (MAME 2003-Plus)", {".zip"}), "FBN": ("Arcade (FinalBurn Neo)", {".zip"}),
    "CPS1": ("Capcom CPS1", {".zip"}), "CPS2": ("Capcom CPS2", {".zip"}), "CPS3": ("Capcom CPS3", {".zip"}),
    "AMIGA": ("Amiga", {".adf", ".lha", ".hdf", ".m3u", ".zip"}), "P8": ("PICO-8", {".p8", ".png"}),
}
DISC_TAGS = {"SEGACD", "PCECD", "PS"}
ARCADE_TAGS = {"NAOMI", "AW", "NG", "MAME", "FBN", "CPS1", "CPS2", "CPS3"}
# same list as the fork's folder_aliases (workspace/all/common/utils.c): bare folder name -> tag
ALIASES = {
    "nes": "FC", "famicom": "FC", "fc": "FC", "fds": "FC", "snes": "SFC", "sfc": "SFC", "superfamicom": "SFC",
    "gb": "GB", "gbc": "GBC", "gba": "GBA", "sgb": "SGB", "vb": "VB", "virtualboy": "VB", "pokemini": "PKM",
    "n64": "N64", "sg1000": "SMS", "sg-1000": "SMS", "mastersystem": "SMS", "sms": "SMS", "markiii": "SMS",
    "gamegear": "GG", "gg": "GG", "megadrive": "MD", "md": "MD", "genesis": "MD", "megacd": "SEGACD",
    "segacd": "SEGACD", "sega32x": "32X", "32x": "32X", "dreamcast": "DC", "dc": "DC", "naomi": "NAOMI",
    "atomiswave": "AW", "pcengine": "PCE", "pce": "PCE", "tg16": "PCE", "tg-16": "PCE", "turbografx16": "PCE",
    "pcenginecd": "PCECD", "pcecd": "PCECD", "tg-cd": "PCECD", "tgcd": "PCECD", "turbografxcd": "PCECD",
    "psx": "PS", "ps1": "PS", "ps": "PS", "psp": "PSP", "neogeo": "NG", "ngp": "NGP", "ngpc": "NGPC",
    "mame": "MAME", "mame2003plus": "MAME", "fbneo": "FBN", "fbn": "FBN", "fba": "FBN", "cps1": "CPS1",
    "cps2": "CPS2", "cps3": "CPS3", "amiga": "AMIGA", "pico8": "P8", "pico-8": "P8",
}
# extensions that belong to exactly one system: a file with one of these in the wrong folder can be moved
UNIQUE_EXT = {".nes": "FC", ".fds": "FC", ".sfc": "SFC", ".smc": "SFC", ".gba": "GBA", ".vb": "VB",
              ".min": "PKM", ".z64": "N64", ".n64": "N64", ".v64": "N64", ".sms": "SMS", ".sg": "SMS",
              ".gg": "GG", ".md": "MD", ".gen": "MD", ".smd": "MD", ".32x": "32X", ".gdi": "DC", ".cdi": "DC",
              ".pce": "PCE", ".sgx": "PCE", ".pbp": "PS", ".cso": "PSP", ".ngp": "NGP", ".ngc": "NGPC",
              ".adf": "AMIGA", ".lha": "AMIGA", ".p8": "P8", ".gb": "GB", ".gbc": "GBC"}
IGNORE_EXT = {".txt", ".srm", ".sav", ".state", ".cfg", ".xml", ".dat", ".pdf", ".jpg", ".db", ".ini", ".json",
              ".nfo", ".md5", ".sha1", ".log", ".ips", ".bps", ".ups"}
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}

TAG_RE = re.compile(r"\(([A-Z0-9]+)\)\s*$")


def folder_tag(name):
    m = TAG_RE.search(name)
    if m:
        return m.group(1)
    return ALIASES.get(name.strip().lower())


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def find_ci(folder, name):
    """Real path of `name` in folder, ignoring case (FAT/exFAT cards are case-insensitive on the device)."""
    try:
        for n in os.listdir(folder):
            if n.lower() == name.lower():
                return os.path.join(folder, n)
    except OSError:
        pass
    return None


# ---------- BIOS ----------
BIOS_LINE = re.compile(r"^\s+(\S+\.[A-Za-z0-9]+)(?:\s+md5\s+([0-9a-f]{32})(?:\s+or\s+([0-9a-f]{32}))?)?\s*(?:\((.*)\))?\s*$")


def read_bios_readme(card, tag):
    """(header, [entries]) from Bios/<tag>/README - BIOS.txt; entry = {name, md5s, note, optional}."""
    fp = os.path.join(card, "Bios", tag, "README - BIOS.txt")
    try:
        with open(fp, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return None, []
    entries = []
    for ln in lines[1:]:
        m = BIOS_LINE.match(ln)
        if m:
            note = m.group(4) or ""
            entries.append({"name": m.group(1), "md5s": [x for x in m.group(2, 3) if x], "note": note,
                            "optional": "optional" in note.lower()})
    return (lines[0] if lines else ""), entries


def bios_checks(card, tags_with_games, games_dirs):
    """One row per system that has games and has BIOS notes."""
    rows = []
    for tag in sorted(tags_with_games):
        rtag = "DC" if tag in ("DC", "NAOMI", "AW") else tag
        header, entries = read_bios_readme(card, rtag)
        if header is None:
            continue
        folder = os.path.join(card, "Bios", "DC", "dc") if rtag == "DC" else os.path.join(card, "Bios", rtag)
        low = header.lower()
        if tag == "NAOMI":
            entries = [e for e in entries if e["name"] == "naomi.zip"]
        elif tag == "AW":
            entries = [e for e in entries if e["name"] == "awbios.zip"]
        elif tag == "DC":
            entries = [e for e in entries if e["name"] not in ("naomi.zip", "awbios.zip")]
        if tag == "NG":  # README names neogeo.zip in prose
            entries = [{"name": "neogeo.zip", "md5s": [], "note": "same set version as your games", "optional": False}]
        if not entries:
            continue
        required = tag in ("NAOMI", "AW", "NG") or "(required" in low
        if tag == "FC":  # only Disk System games need it
            required = any(f.lower().endswith(".fds") for d in games_dirs.get("FC", []) for f in _files(d))
        files = []
        for e in entries:
            p = find_ci(folder, e["name"])
            if not p and tag == "NG":
                p = next((find_ci(d, "neogeo.zip") for d in games_dirs.get("NG", []) if find_ci(d, "neogeo.zip")), None)
            st = "missing"
            if p:
                st = "ok" if not e["md5s"] else ("ok" if md5(p) in e["md5s"] else "bad")
            files.append({"name": e["name"], "status": st, "note": e["note"], "optional": e["optional"]})
        need = [f for f in files if not f["optional"]]
        good = any(f["status"] == "ok" for f in need)
        if any(f["status"] == "bad" for f in files):
            status = "bad"
        elif good:
            status = "ok"
        else:
            status = "missing" if required else "optional"
        rows.append({"tag": tag, "name": SYSTEMS.get(tag, (tag,))[0],
                     "folder": os.path.relpath(folder, card).replace(os.sep, "/"),
                     "status": status, "required": required, "files": files})
    return rows


def _files(d):
    try:
        return [n for n in os.listdir(d) if os.path.isfile(os.path.join(d, n))]
    except OSError:
        return []


# ---------- games ----------
def scan_folder(path, tag):
    """Count games in one system folder and list odd files. Looks one level into sub-folders."""
    exts = SYSTEMS[tag][1]
    games, wrong, junk, loose_bin, subdirs = 0, [], [], [], []
    names = []
    for root, dirs, files in os.walk(path):
        rel = os.path.relpath(root, path)
        dirs[:] = [d for d in dirs if not d.startswith(".")] if rel == "." else []
        if rel != ".":
            subdirs.append(rel)
        low = {f.lower() for f in files}
        m3u_refs = set()
        for f in files:
            if f.lower().endswith(".m3u"):
                try:
                    with open(os.path.join(root, f), encoding="utf-8", errors="replace") as fh:
                        m3u_refs |= {ln.strip().lower() for ln in fh if ln.strip() and not ln.startswith("#")}
                except OSError:
                    pass
        for f in files:
            fp = os.path.join(root, f)
            if f.startswith("._") or f in JUNK:
                junk.append(fp)
                continue
            if f.startswith("."):
                continue
            ext = os.path.splitext(f)[1].lower()
            if ext in IGNORE_EXT or f.lower() in m3u_refs:
                continue
            if tag in ("NAOMI", "AW") and rel != "." and ext == ".chd":
                continue  # GD-ROM data beside the game's zip
            if ext not in exts:
                wrong.append(fp)
                continue
            if ext == ".bin" and tag in DISC_TAGS:
                if os.path.splitext(f)[0].lower() + ".cue" not in low and not any(c.endswith(".cue") for c in low):
                    loose_bin.append(fp)
                continue  # bin + cue = one game, counted by its cue
            if ext == ".png" and tag == "P8" and not f.lower().endswith(".p8.png"):
                continue
            games += 1
            names.append(f)
    return {"games": games, "wrong": wrong, "junk": junk, "loose_bin": loose_bin, "names": names}


def check(card):
    """Whole-card check. Returns (report for the page, fixes by id)."""
    problems, fixes, systems = [], {}, []
    roms = os.path.join(card, "Roms")
    rel = lambda p: os.path.relpath(p, card).replace(os.sep, "/")

    def add(level, text, fix=None):
        item = {"level": level, "text": text}
        if fix:
            fid = f"f{len(fixes) + 1}"
            fixes[fid] = fix
            item["fix"] = {"id": fid, "label": fix["label"]}
        problems.append(item)

    if not os.path.isdir(roms):
        add("bad", "There is no Roms folder. Put the card in the device and turn it on once: the first start makes all the folders.")
        return {"systems": [], "bios": [], "problems": problems, "summary": {"games": 0, "systems": 0}}, fixes

    folders = sorted(n for n in os.listdir(roms) if os.path.isdir(os.path.join(roms, n)) and not n.startswith("."))
    by_tag = {}
    for n in folders:
        t = folder_tag(n)
        if t in SYSTEMS:
            by_tag.setdefault(t, []).append(os.path.join(roms, n))

    def target_folder(tag):  # where a moved file should go: the folder of that system with most games, else the first
        cands = by_tag.get(tag) or []
        return max(cands, key=lambda d: (sum(1 for _ in os.scandir(d)), -len(d))) if cands else None

    all_junk, games_dirs, tags_with_games = [], {}, set()
    for n in folders:
        path = os.path.join(roms, n)
        tag = folder_tag(n)
        if tag not in SYSTEMS:
            entries = [e for e in os.listdir(path) if not e.startswith(".")]
            if entries:
                add("bad", f"Roms/{n}: BlinkUI does not know this folder, so its {len(entries)} file(s) will not show. "
                    "Move them into the right system folder (the ones ending in a tag like (MD)).")
            continue
        r = scan_folder(path, tag)
        all_junk += r["junk"]
        if r["games"]:
            tags_with_games.add(tag)
            games_dirs.setdefault(tag, []).append(path)
        systems.append({"folder": n, "tag": tag, "system": SYSTEMS[tag][0], "games": r["games"],
                        "issues": len(r["wrong"]) + len(r["loose_bin"])})
        for fp in r["wrong"]:
            ext = os.path.splitext(fp)[1].lower()
            dest_tag = UNIQUE_EXT.get(ext)
            dest = target_folder(dest_tag) if dest_tag and dest_tag != tag else None
            if dest:
                add("warn", f"{rel(fp)} is a {SYSTEMS[dest_tag][0]} game in the {SYSTEMS[tag][0]} folder.",
                    {"kind": "move", "src": fp, "dst": os.path.join(dest, os.path.basename(fp)),
                     "label": f"Move to {os.path.basename(dest)}"})
            else:
                add("warn", f"{rel(fp)}: {ext or 'no extension'} files do not run in {SYSTEMS[tag][0]}. "
                    f"It takes: {', '.join(sorted(SYSTEMS[tag][1]))}.")
        for fp in r["loose_bin"]:
            add("warn", f"{rel(fp)}: a .bin disc file needs its .cue file beside it (or convert the disc to .chd).")

    # files dropped straight into Roms/
    for f in os.listdir(roms):
        fp = os.path.join(roms, f)
        if os.path.isfile(fp) and not f.startswith(".") and f not in JUNK and not f.lower().endswith(".txt"):
            dest_tag = UNIQUE_EXT.get(os.path.splitext(f)[1].lower())
            dest = target_folder(dest_tag) if dest_tag else None
            fix = {"kind": "move", "src": fp, "dst": os.path.join(dest, f), "label": f"Move to {os.path.basename(dest)}"} if dest else None
            add("warn", f"Roms/{f} is not in a system folder, so it will not show.", fix)
        elif f.startswith("._") or f in JUNK:
            all_junk.append(fp)

    bios = bios_checks(card, tags_with_games, games_dirs)
    for b in bios:
        if b["status"] == "missing":
            need = [f["name"] for f in b["files"] if not f["optional"]]
            names = need[0] if len(need) == 1 else "one of " + ", ".join(need)
            add("bad", f"{b['name']} needs BIOS: {names} in {b['folder']}. Its games will not start without it.")
        elif b["status"] == "bad":
            names = ", ".join(f["name"] for f in b["files"] if f["status"] == "bad")
            add("warn", f"{b['name']} BIOS {names} is not the right file (checksum does not match). Replace it with a good copy.")

    # Mac "._" files show up as broken games in the menu
    for d in ("Bios", "Collections"):
        for root, _, files in os.walk(os.path.join(card, d)):
            all_junk += [os.path.join(root, f) for f in files if f.startswith("._") or f in JUNK]
    if all_junk:
        add("warn", f"{len(all_junk)} hidden helper file(s) made by macOS or Windows (._name, .DS_Store). "
            "The ._ ones show up as broken games.", {"kind": "delete", "paths": all_junk, "label": "Remove them"})

    try:
        import shutil
        free = shutil.disk_usage(card).free
        if free < 200e6:
            add("warn", f"The card is nearly full ({free / 1e6:.0f} MB free). Saves and game info need some room.")
    except OSError:
        pass

    systems.sort(key=lambda s: (-s["games"], s["folder"]))
    summary = {"games": sum(s["games"] for s in systems), "systems": len(tags_with_games),
               "bad": sum(p["level"] == "bad" for p in problems), "warn": sum(p["level"] == "warn" for p in problems)}
    return {"systems": systems, "bios": bios, "problems": problems, "summary": summary}, fixes


def apply_fix(card, fix):
    """Carry out one planned fix. Only moves/deletes inside the card, never overwrites."""
    real = os.path.realpath(card) + os.sep
    inside = lambda p: os.path.realpath(p).startswith(real)
    if fix["kind"] == "move":
        src, dst = fix["src"], fix["dst"]
        if not (inside(src) and inside(dst)):
            raise ValueError("outside the card")
        if os.path.exists(dst):
            raise ValueError(f"{os.path.basename(dst)} already exists there: nothing moved")
        os.replace(src, dst)
        return f"Moved {os.path.basename(src)}"
    if fix["kind"] == "delete":
        n = 0
        for p in fix["paths"]:
            base = os.path.basename(p)
            if inside(p) and (base.startswith("._") or base in JUNK) and os.path.isfile(p):
                os.remove(p)
                n += 1
        return f"Removed {n} file(s)"
    raise ValueError("unknown fix")
