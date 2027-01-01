"""Sets check for BlinkUI Companion: are the game files the ones the emulators expect?

- Cartridge systems: each file's checksum against libretro's copy of the No-Intro lists.
- Disc systems: names against libretro's copy of the Redump lists (CHD files cannot be checksummed that way).
- Arcade (MAME and FBN folders, CPS3): every file inside each zip against the emulator's own DAT, so it can say
  "complete", "needs its parent zip", "files missing" or "made for another version".
- CPS2 trap: modern FBNeo CPS2 sets carry .key files; the CPS2 folder's older emulator cannot use them.
Lists are downloaded once and kept in the cache folder. Read-only: moves are offered as fixes.
"""
import io, json, os, threading, urllib.parse, zipfile
import xml.etree.ElementTree as ET

import cardcheck
from gameinfo_job import gi

CACHE = os.path.join(gi.CACHE_DIR, "sets")
DATS = {  # id -> (url, file inside a zip or None)
    # pinned to the core commits in tools/pp_release_cores.sh: update together
    "mame2003plus": ("https://raw.githubusercontent.com/libretro/mame2003-plus-libretro/d97e113e5b8ed624716ac837b77d8cc3ff68e96c/metadata/mame2003-plus-roms.zip",
                     "mame2003-plus-roms.xml"),
    "fbneo": ("https://raw.githubusercontent.com/libretro/FBNeo/8b3b3d8b56b079116f2fed320bf9de961234c066/dats/"
              + urllib.parse.quote("FinalBurn Neo (ClrMame Pro XML, Arcade only).dat"), None),
}
FOLDER_DAT = {"MAME": "mame2003plus", "FBN": "fbneo", "CPS3": "fbneo"}
NAME_ONLY = {"CPS1": "fbneo", "CPS2": "fbneo", "NG": "fbneo"}  # FB Alpha 2012 sets: names mostly match FBNeo
BIOS_SETS = {"neogeo", "naomi", "awbios", "pgm", "decocass", "skns", "cpzn1", "cpzn2", "nmk004", "isgsm"}
MAX_ITEMS = 150  # problems listed per folder


def load_arcade_dat(did):
    """{set: [romof, [crc, ...], [crc that come from the parent/BIOS, ...]]}, cached as JSON."""
    cp = os.path.join(CACHE, did + ".json")
    if os.path.exists(cp):
        with open(cp, encoding="utf-8") as f:
            return json.load(f)
    url, inner = DATS[did]
    raw = gi.fetch(url)
    if not raw:
        raise RuntimeError(f"could not download the {did} list")
    if inner:
        raw = zipfile.ZipFile(io.BytesIO(raw)).read(inner)
    out = {}
    for ev, el in ET.iterparse(io.BytesIO(raw)):
        if el.tag in ("game", "machine"):
            own, merged = [], []
            for r in el.findall("rom"):
                crc = (r.get("crc") or "").lower()
                if not crc or r.get("status") == "nodump":
                    continue
                (merged if r.get("merge") else own).append(crc)
            out[el.get("name")] = [el.get("romof") or el.get("cloneof") or "", own, merged]
            el.clear()
    os.makedirs(CACHE, exist_ok=True)
    with open(cp, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return out


def zip_crcs(path):
    try:
        with zipfile.ZipFile(path) as z:
            return {"%08x" % i.CRC for i in z.infolist() if not i.is_dir()}, [i.filename for i in z.infolist()]
    except (zipfile.BadZipFile, OSError):
        return None, []


def check_arcade_set(dat, s, have, folder, bios_dir):
    """Status of one arcade zip against its DAT entry."""
    romof, own, merged = dat[s]
    need = own + merged
    if not need:
        return "ok", ""
    missing = [c for c in need if c not in have]
    if not missing:
        return "ok", ""
    # the rest may be in the parent / BIOS zip (split sets)
    chain, p, seen = set(), romof, set()
    parents = []
    while p and p not in seen:
        seen.add(p)
        pz = os.path.join(folder, p + ".zip")
        if not os.path.exists(pz) and bios_dir:
            pz = os.path.join(bios_dir, p + ".zip")
        if os.path.exists(pz):
            c, _ = zip_crcs(pz)
            chain |= c or set()
        else:
            parents.append(p)
        p = dat.get(p, [""])[0]
    still = [c for c in missing if c not in chain]
    if not still:
        return "ok", ""
    if len(still) > len(need) / 2 and not any(c in have for c in own[:3]):
        return "wrong_version", f"most files do not match this emulator's version of {s}"
    if parents:
        return "needs_parent", f"needs {', '.join(x + '.zip' for x in parents)} beside it ({len(still)} of {len(need)} files are in it)"
    return "incomplete", f"{len(still)} of {len(need)} files missing or wrong"


def nointro_index(systems, redump=False):
    crcs, names = {}, {}
    for system in systems:
        kind = "redump" if redump else "no-intro"
        path = f"metadat/{kind}/{urllib.parse.quote(system)}.dat"
        raw = gi.fetch(gi.LR_DB + path, f"metadat/{kind}/{system}.dat")
        for g in gi.parse_dat(raw.decode("utf-8", "replace") if raw else ""):
            n = g.get("comment") or g.get("name") or ""
            if g.get("crc"):
                crcs[g["crc"].upper()] = n
            if n:
                names[n.lower()] = n
    return crcs, names


class SetsJob:
    def __init__(self, card):
        self.card = card
        self.state = {"phase": "checking", "done": 0, "total": 0, "step": "", "error": None, "folders": []}
        self.fixes = {}
        threading.Thread(target=self._run, daemon=True).start()

    def _fix(self, src, dst_folder, label):
        fid = f"s{len(self.fixes) + 1}"
        self.fixes[fid] = {"kind": "move", "src": src, "dst": os.path.join(dst_folder, os.path.basename(src)), "label": label}
        return {"id": fid, "label": label}

    def _run(self):
        st = self.state
        try:
            roms = os.path.join(self.card, "Roms")
            folders = []
            for fo in sorted(os.listdir(roms)):
                d, tag = os.path.join(roms, fo), cardcheck.folder_tag(fo)
                if tag in cardcheck.SYSTEMS and os.path.isdir(d):
                    files = [f for f in os.listdir(d) if not f.startswith(".") and os.path.isfile(os.path.join(d, f))
                             and os.path.splitext(f)[1].lower() in cardcheck.SYSTEMS[tag][1]]
                    if files:
                        folders.append((fo, d, tag, sorted(files)))
            st["total"] = sum(len(x[3]) for x in folders)
            by_tag = {}
            for fo, d, tag, _ in folders:
                by_tag.setdefault(tag, d)
            all_tags = {cardcheck.folder_tag(f) for f in os.listdir(roms)}
            folder_of = lambda t: next((os.path.join(roms, f) for f in sorted(os.listdir(roms)) if cardcheck.folder_tag(f) == t), None)
            dats = {}
            for fo, d, tag, files in folders:
                st["step"] = fo
                res = {"folder": fo, "tag": tag, "system": cardcheck.SYSTEMS[tag][0], "kind": "", "counts": {}, "items": []}
                cnt = res["counts"]

                def item(level, f, text, fix=None):
                    if len(res["items"]) < MAX_ITEMS:
                        res["items"].append({"level": level, "file": f, "text": text, "fix": fix})
                if tag in FOLDER_DAT or tag in NAME_ONLY:
                    did = FOLDER_DAT.get(tag) or NAME_ONLY[tag]
                    st["step"] = f"{fo}: getting the set list (first time only)"
                    dat = dats.get(did) or dats.setdefault(did, load_arcade_dat(did))
                    other_id = "fbneo" if did == "mame2003plus" else "mame2003plus"
                    res["kind"] = {"mame2003plus": "MAME 2003-Plus set", "fbneo": "FinalBurn Neo set"}[did] + (" (names only)" if tag in NAME_ONLY else "")
                    bios_dir = os.path.join(self.card, "Bios", tag)
                    for f in files:
                        st["done"] += 1
                        s = f[:-4]
                        if s.lower() in BIOS_SETS:
                            continue
                        have, names = zip_crcs(os.path.join(d, f))
                        if have is None:
                            cnt["bad"] = cnt.get("bad", 0) + 1
                            item("bad", f, "not a readable zip file (damaged copy?)")
                            continue
                        if tag == "CPS2" and any(n.lower().endswith(".key") for n in names):
                            dst = folder_of("FBN")
                            cnt["move"] = cnt.get("move", 0) + 1
                            item("bad", f, "modern FBNeo CPS2 set (has a .key file): the CPS2 folder needs the older FB Alpha 0.2.97.28 set. It runs from Arcade (FBN).",
                                 self._fix(os.path.join(d, f), dst, "Move to Arcade (FBN)") if dst else None)
                            continue
                        if s not in dat:
                            other = dats.get(other_id) or dats.setdefault(other_id, load_arcade_dat(other_id))
                            dst_tag = "FBN" if other_id == "fbneo" else "MAME"
                            dst = folder_of(dst_tag) if s in other and tag in ("MAME", "FBN") else None
                            cnt["unknown"] = cnt.get("unknown", 0) + 1
                            item("warn", f, f"not a {res['kind']} name." + (f" It is a {'FinalBurn Neo' if dst_tag == 'FBN' else 'MAME 2003-Plus'} set." if dst else " Renamed, or a set from another emulator."),
                                 self._fix(os.path.join(d, f), dst, f"Move to {os.path.basename(dst)}") if dst else None)
                            continue
                        if tag in NAME_ONLY:
                            cnt["ok"] = cnt.get("ok", 0) + 1
                            continue
                        status, why = check_arcade_set(dat, s, have, d, bios_dir)
                        cnt[status] = cnt.get(status, 0) + 1
                        if status != "ok":
                            item("bad" if status == "wrong_version" else "warn", f, why)
                elif tag in gi.LR_SYS and tag not in ("DC", "PSP", "PS", "SEGACD", "PCECD", "NAOMI", "AW", "AMIGA", "P8"):
                    res["kind"] = "No-Intro"
                    st["step"] = f"{fo}: getting the No-Intro list (first time only)"
                    key = tuple(gi.LR_SYS[tag])
                    crcs, names = dats.get(key) or dats.setdefault(key, nointro_index(gi.LR_SYS[tag]))
                    for f in files:
                        st["done"] += 1
                        p = os.path.join(d, f)
                        crc = gi.game_crc(p)
                        if crc and crc.upper() in crcs:
                            good = crcs[crc.upper()]
                            if os.path.splitext(f)[0].lower() == good.lower():
                                cnt["ok"] = cnt.get("ok", 0) + 1
                            else:
                                cnt["renamed"] = cnt.get("renamed", 0) + 1
                                item("info", f, f"good copy, set name is \"{good}\" (the set name helps game info and collections find it)")
                        else:
                            cnt["unknown"] = cnt.get("unknown", 0) + 1
                            item("info", f, "not in No-Intro: normal for translations, hacks and homebrew; otherwise it may be a bad copy"
                                 if crc else "zip with more than one file inside: No-Intro sets have one game per zip")
                elif tag in ("PS", "SEGACD", "PCECD", "DC", "PSP"):
                    res["kind"] = "Redump (names)"
                    st["step"] = f"{fo}: getting the Redump list (first time only)"
                    key = ("redump",) + tuple(gi.LR_SYS.get(tag, []))
                    _, names = dats.get(key) or dats.setdefault(key, nointro_index(gi.LR_SYS.get(tag, []), redump=True))
                    for f in files:
                        st["done"] += 1
                        stem = os.path.splitext(f)[0].lower()
                        if f.lower().endswith(".bin"):
                            continue
                        if stem in names or (len(stem) > 8 and any(n.startswith(stem) for n in names)):
                            cnt["ok"] = cnt.get("ok", 0) + 1
                        else:
                            cnt["unknown"] = cnt.get("unknown", 0) + 1
                            item("info", f, "name not in Redump: fine if it plays; renamed discs miss out on game info")
                else:
                    res["kind"] = "not checked"
                    st["done"] += len(files)
                    cnt["files"] = len(files)
                st["folders"].append(res)
            st["phase"], st["step"] = "done", ""
        except Exception as e:
            st["phase"], st["error"] = "error", f"{type(e).__name__}: {e}"
