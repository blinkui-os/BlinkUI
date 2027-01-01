"""Collections for BlinkUI Companion: builds curated lists from "sources" against the games on the card.

A source is one JSON file (format blinkui-collections-source/1, see tools/collections_sources.py and
docs/collections.md). Built-in sources live in sources/ next to this file; your own go in the settings
folder's sources/ (shown on the Collections screen). Lists we write start with MARK, so lists you made
yourself are never changed or removed.
"""
import collections, importlib.util, json, os, re, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
FMT = "blinkui-collections-source/1"
MARK = "# made by blinkui-collections\n"
import cardcheck  # noqa: E402

_src = next(p for p in (os.path.join(HERE, "blinkui-collections.py"), os.path.join(HERE, "..", "blinkui-collections.py"))
            if os.path.isfile(p))
_spec = importlib.util.spec_from_file_location("blinkui_collections", _src)
bc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bc)
bc.ALIASES.update(cardcheck.ALIASES)


def source_dirs(conf_dir):
    return [("built-in", os.path.join(HERE, "sources")), ("yours", os.path.join(conf_dir, "sources"))]


def load_sources(conf_dir):
    out, errors = [], []
    for kind, d in source_dirs(conf_dir):
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".json"):
                continue
            try:
                with open(os.path.join(d, fn), encoding="utf-8") as f:
                    s = json.load(f)
                if s.get("format") != FMT or not isinstance(s.get("lists"), list):
                    raise ValueError("not a BlinkUI collection source")
                s["kind"] = kind
                s.setdefault("id", fn[:-5])
                out.append(s)
            except (OSError, ValueError) as e:
                errors.append(f"{fn}: {e}")
    return out, errors


def summary(s):
    systems = collections.Counter(L["system"] for L in s["lists"])
    return {"id": s["id"], "name": s.get("name", s["id"]), "about": s.get("about", ""), "url": s.get("url", ""),
            "licence": s.get("licence", ""), "credits": s.get("credits", []), "kind": s["kind"],
            "lists": len(s["lists"]), "systems": dict(systems), "has_mature": bool((s.get("flags") or {}).get("mature"))}


def display(name):  # MinUI's getDisplayName, to check shortcut names show as meant
    name = os.path.basename(name)
    while "." in name:
        i = name.rfind(".")
        if 2 < len(name) - i <= 5:
            name = name[:i]
        else:
            break
    work = name
    while True:
        i = max(name.rfind("("), name.rfind("["))
        if i <= 0:
            break
        name = name[:i]
    return (name or work).rstrip()


def stub_name(title):
    n = re.sub(r":\s*", " - ", title)
    n = re.sub(r'["*?<>|/\\]', "-", n)
    n = re.sub(r"\s*[(\[][^)\]]*[)\]]", "", n).strip(" -.")  # "1942 (set 1)" -> "1942"; clashes get " - 2"
    while display(n + ".arc") != n and "." in n:
        i = n.rfind(".")
        n = (n[:i] + n[i + 1:]).strip()
    return n


class CardIndex:
    """What is on the card, indexed for each match kind (built once per run)."""

    def __init__(self, card):
        self.card, roms = card, os.path.join(card, "Roms")
        self.titles, self.sums = bc.index_card(roms, os.path.join(card, ".blinkui-collections-cache.json"))
        self.sets = collections.defaultdict(dict)   # tag -> {set name: folder}
        self.prefix = collections.defaultdict(dict)  # tag -> {lower prefix: (folder, file)}
        for fo in sorted(os.listdir(roms)):
            d, tag = os.path.join(roms, fo), cardcheck.folder_tag(fo)
            if not tag or not os.path.isdir(d):
                continue
            for f in sorted(os.listdir(d)):
                if f.startswith("."):
                    continue
                if f.lower().endswith(".zip") and tag in cardcheck.ARCADE_TAGS and not f.lower().startswith(("neogeo.", "naomi.", "awbios.")):
                    self.sets[tag][f[:-4]] = fo
                if tag == "AMIGA":
                    self.prefix[tag].setdefault(f.split("_")[0].split(".")[0].lower(), (fo, f))

    def find(self, src, L, entry):
        """Card path ("/Roms/<folder>/<file>") for one list entry, plus the set name for arcade, or None."""
        kind = src.get("match")
        name = entry["name"] if isinstance(entry, dict) else entry
        if kind == "set":
            cands = [name] + (src.get("clones") or {}).get(name, [])
            for tag in reversed(L["tags"]):  # dedicated folders (CPS2, NG...) before the general ones
                for s in cands:
                    if s in self.sets.get(tag, {}):
                        return (self.sets[tag][s], s + ".zip", s)
            return None
        if kind == "prefix":
            for tag in L["tags"]:
                h = self.prefix.get(tag, {}).get(name.lower())
                if h:
                    return (h[0], h[1], None)
            return None
        sha = entry.get("sha1", "") if isinstance(entry, dict) else ""
        hits = [h for h in self.sums.get(sha, []) if cardcheck.folder_tag(h[0]) in L["tags"]] if sha else []
        if not hits:
            for tag in L["tags"]:
                for n in [name] + (name.split(" ~ ") if " ~ " in name else []):
                    hits = self.titles[tag].get(bc.norm(n, True))
                    if hits:
                        break
                if hits:
                    break
        if hits:
            h = sorted(hits, key=lambda x: (len(x[1]), x[1]))[0]
            return (h[0], h[1], None)
        return None


def plan(card, sources, chosen, mature):
    """Which lists would be written, with the games found on this card."""
    idx = CardIndex(card)
    out = []
    for s in sources:
        if s["id"] not in chosen:
            continue
        adult = set() if mature else set((s.get("flags") or {}).get("mature", []))
        for L in s["lists"]:
            if not mature and L["path"].endswith("/Mature"):
                continue
            got, seen = [], set()
            for e in L["games"]:
                nm = e["name"] if isinstance(e, dict) else e
                if nm in adult:
                    continue
                h = idx.find(s, L, e)
                if h and (h[0], h[1]) not in seen:
                    seen.add((h[0], h[1]))
                    title = (s.get("titles") or {}).get(h[2], h[2]) if h[2] else None
                    got.append({"folder": h[0], "file": h[1], "title": title})
            if len(got) >= L.get("min", 3):
                if not L.get("ranked"):
                    got.sort(key=lambda g: (g["title"] or display(g["file"])).lower())
                out.append({"source": s["id"], "system": L["system"], "path": L["path"], "games": got, "of": len(L["games"])})
    return out


def write(card, lists):
    """Write the planned lists (and arcade shortcuts). Returns (written, kept_yours)."""
    root = os.path.join(card, "Collections")
    written = kept = 0
    stubs, used = {}, collections.defaultdict(set)
    for L in lists:
        parts = [bc.safe(L["system"])] + [p for p in L["path"].split("/") if p]
        fp = os.path.join(root, *parts[:-1], parts[-1] + ".txt")
        if os.path.exists(fp):
            with open(fp, encoding="utf-8", errors="replace") as f:
                if not f.read(len(MARK)) == MARK:
                    kept += 1
                    continue
        lines = []
        for g in L["games"]:
            if g["title"]:  # arcade: a shortcut with the game's real name (zips must keep their set names)
                key = (g["folder"], g["file"])
                if key not in stubs:
                    d = os.path.join(card, "Roms", g["folder"], ".stubs")
                    os.makedirs(d, exist_ok=True)
                    base = n = stub_name(g["title"]) or g["file"][:-4]
                    i = 2
                    while n.lower() in used[g["folder"]]:  # two games with the same name in one folder
                        n = f"{base} - {i}"
                        i += 1
                    used[g["folder"]].add(n.lower())
                    with open(os.path.join(d, n + ".arc"), "w", encoding="utf-8") as f:
                        f.write(f"Roms/{g['folder']}/{g['file']}")
                    stubs[key] = n
                lines.append(f"/Roms/{g['folder']}/.stubs/{stubs[key]}.arc")
            else:
                lines.append(f"/Roms/{g['folder']}/{g['file']}")
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(MARK + "\n".join(lines) + "\n")
        written += 1
    return written, kept


def remove_ours(card):
    """Delete every list we made (and the arcade shortcuts). Your own lists stay."""
    root, n = os.path.join(card, "Collections"), 0
    for r, ds, fs in os.walk(root, topdown=False):
        for f in fs:
            p = os.path.join(r, f)
            if f.endswith(".txt"):
                with open(p, encoding="utf-8", errors="replace") as fh:
                    if fh.read(len(MARK)) == MARK:
                        os.remove(p)
                        n += 1
        if r != root and not os.listdir(r):
            os.rmdir(r)
    roms = os.path.join(card, "Roms")
    for fo in os.listdir(roms):
        sd = os.path.join(roms, fo, ".stubs")
        if os.path.isdir(sd) and all(x.endswith(".arc") for x in os.listdir(sd)):
            shutil.rmtree(sd)
    return n


def ours_on_card(card):
    root, n = os.path.join(card, "Collections"), 0
    for r, ds, fs in os.walk(root):
        for f in fs:
            if f.endswith(".txt"):
                with open(os.path.join(r, f), encoding="utf-8", errors="replace") as fh:
                    n += fh.read(len(MARK)) == MARK
    return n
