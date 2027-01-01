#!/usr/bin/env python3
"""BlinkUI GPL source bundle (release plan step 1).

Builds one folder that holds the complete source for every GPL (and other copyleft) part of a BlinkUI
release image, so the source offer does not depend on anyone else's server staying up:

  paperplane/   PaperPlaneOS + paperplane-menu as git bundles at the tag the image is based on
  upstream/     every upstream archive that PaperPlane's build pins by SHA-256 (kernel, U-Boot, TF-A,
                BusyBox, Mesa, SDL, the cores it builds...), checked against the pin
  debian/       the Debian source packages behind every Debian binary PaperPlane puts in the image
  cores/        the exact source of every core BlinkUI builds itself (commit from the build manifests;
                our patches live in the BlinkUI repo under deploy/paperplane/patches)
  SOURCES.md    what is where, with SHA-256 of every file

Our own changes (image scripts, start.sh, kernel command line, strip list, SDL patch) are in the
public BlinkUI repository itself, which is the rest of the source offer.

Usage: tools/pp_gpl_sources.py [--out DIR] [--only paperplane,upstream,debian,cores]
Downloads are cached in <out>/../gpl-cache so a rerun only fetches what is new.
"""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys, tarfile, time, urllib.request, urllib.parse

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.abspath(__file__))
PP_SRC = os.environ.get("PP_SRC", f"{HOME}/retro/retro_work/src/paperplane")
PP_MENU_SRC = os.environ.get("PP_MENU_SRC", f"{HOME}/retro/retro_work/src/paperplane-menu")
PP_TAG = os.environ.get("PP_TAG", "v0.2.0")   # the PaperPlane release the image is built on
WORK = os.environ.get("W", f"{HOME}/retro/retro_work/os/pp-minui")
HWSRC = os.environ.get("HWSRC", f"{HOME}/retro/retro_work/src/hwcores")
UAE_SRC = os.environ.get("UAE_SRC", f"{HOME}/retro/retro_work/src/libretro-uae")
UA = "blinkui-gpl-sources/1"

# cores built outside the relcores manifests (tools/pp_hwcores_build.sh): name, repo, commit or local clone
HWCORES = [
    ("parallel_n64", "https://github.com/libretro/parallel-n64", "3c5da52a6b205e2e82cc0a2f5b7542c809b20e43"),
    ("flycast_old", "https://github.com/libretro/flycast", "0f1e1e384acffedcd2c3ba386ca7307dfeeef58e"),
    ("ppsspp", "local:" + f"{HWSRC}/ppsspp", "v1.20.4"),  # has submodules: archived from the clone
]


def log(*a):
    print(*a, flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fetch(url, dest, want_sha=None, tries=3):
    if os.path.exists(dest) and (not want_sha or sha256(dest) == want_sha):
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            os.replace(dest + ".part", dest)
            break
        except Exception as e:
            if i == tries - 1:
                raise
            log(f"  retry {url}: {e}")
            time.sleep(5 * (i + 1))
    if want_sha and sha256(dest) != want_sha:
        raise SystemExit(f"SHA-256 mismatch for {url}")
    return dest


def git(*a, cwd=None, out=False):
    r = subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)
    return r.stdout.strip() if out else None


def safe_name(url):
    p = urllib.parse.urlparse(url)
    name = p.path.rstrip("/").split("/")[-1]
    if p.netloc == "codeload.github.com":        # /owner/repo/tar.gz/<ref>
        parts = p.path.strip("/").split("/")
        name = f"{parts[1]}-{parts[-1]}.tar.gz"
    if p.query.startswith("id="):
        name = f"{name}@{p.query[3:13]}"
    return name


# ---------------------------------------------------------------- paperplane
def do_paperplane(out, rows):
    d = os.path.join(out, "paperplane")
    os.makedirs(d, exist_ok=True)
    for src, url, name in ((PP_SRC, "https://github.com/PaperPlaneOS/paperplane", "paperplane"),
                           (PP_MENU_SRC, "https://github.com/PaperPlaneOS/paperplane-menu", "paperplane-menu")):
        if not os.path.isdir(src):
            git("clone", "-q", url, src)
        git("fetch", "-q", "--tags", "origin", cwd=src)
        commit = git("rev-parse", f"{PP_TAG}^{{commit}}", cwd=src, out=True)
        b = os.path.join(d, f"{name}-{PP_TAG}.bundle")
        git("bundle", "create", "-q", b, PP_TAG, cwd=src)
        rows.append((f"paperplane/{os.path.basename(b)}", f"{url} tag {PP_TAG} = {commit} (git clone this file)", sha256(b)))
        log(f"paperplane: {name} {PP_TAG} {commit[:12]}")


# ---------------------------------------------------------------- upstream pins
def pp_json_files():
    files = glob.glob(f"{PP_SRC}/packages/*/package.json") + glob.glob(f"{PP_SRC}/packages/*/pins.json")
    files += glob.glob(f"{PP_SRC}/chips/*/*.json") + glob.glob(f"{PP_SRC}/chips/*/kernel/kernels.json")
    return sorted(set(files))


def walk_pins(o, found):
    if isinstance(o, dict):
        url = o.get("url") or o.get("upstream")
        if url and isinstance(o.get("sha256"), str) and len(o["sha256"]) == 64 and url.startswith("http"):
            found[url] = o["sha256"]
        for v in o.values():
            walk_pins(v, found)
    elif isinstance(o, list):
        for v in o:
            walk_pins(v, found)


def do_upstream(out, cache, rows, fails):
    git("checkout", "-q", PP_TAG, cwd=PP_SRC)
    pins = {}
    for f in pp_json_files():
        if "debian-sets" in f or "/linux-firmware/" in f:   # firmware blobs: binary only, no source exists
            continue
        walk_pins(json.load(open(f)), pins)
    log(f"upstream: {len(pins)} pinned archives")
    d = os.path.join(out, "upstream")
    os.makedirs(d, exist_ok=True)
    for url, want in sorted(pins.items()):
        name = safe_name(url)
        try:
            c = fetch(url, os.path.join(cache, "upstream", name), want)
        except Exception as e:
            fails.append(f"upstream {url}: {e}")
            continue
        dst = os.path.join(d, name)
        if not os.path.exists(dst):
            os.link(c, dst) if os.stat(c).st_dev == os.stat(d).st_dev else shutil.copy2(c, dst)
        rows.append((f"upstream/{name}", url, want))


# ---------------------------------------------------------------- debian sources
def snap_json(path):
    req = urllib.request.Request("https://snapshot.debian.org" + path, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def do_debian(out, cache, rows, fails):
    binaries = {}
    for f in sorted(glob.glob(f"{PP_SRC}/packages/debian-sets/*.json")):
        for p in json.load(open(f)).get("packages", []):
            binaries[(p["name"], p["version"])] = p.get("source", p["name"])
    sources = {}
    for (name, ver), src in sorted(binaries.items()):
        try:
            res = snap_json(f"/mr/binary/{urllib.parse.quote(name)}/")["result"]
            hit = [r for r in res if r["binary_version"] == ver]
            if hit:
                sources[(hit[0]["source"], hit[0]["version"])] = 1
            else:
                fails.append(f"debian {name} {ver}: not in snapshot binary index")
        except Exception as e:
            fails.append(f"debian {name} {ver}: {e}")
    log(f"debian: {len(binaries)} binaries from {len(sources)} source packages")
    d = os.path.join(out, "debian")
    for (src, ver) in sorted(sources):
        try:
            info = snap_json(f"/mr/package/{urllib.parse.quote(src)}/{urllib.parse.quote(ver)}/srcfiles?fileinfo=1")
        except Exception as e:
            fails.append(f"debian source {src} {ver}: {e}")
            continue
        sub = os.path.join(d, f"{src}_{ver}")
        os.makedirs(sub, exist_ok=True)
        for h in info["result"]:
            fi = info["fileinfo"][h["hash"]][0]
            c = os.path.join(cache, "debian", fi["name"])
            try:
                fetch(f"https://snapshot.debian.org/file/{h['hash']}", c)
                if hashlib.sha1(open(c, "rb").read()).hexdigest() != h["hash"]:
                    raise ValueError("sha1 mismatch")
            except Exception as e:
                fails.append(f"debian file {fi['name']}: {e}")
                continue
            dst = os.path.join(sub, fi["name"])
            if not os.path.exists(dst):
                os.link(c, dst)
            rows.append((f"debian/{src}_{ver}/{fi['name']}", f"snapshot.debian.org {fi['archive_name']} {fi['path']}", sha256(dst)))


# ---------------------------------------------------------------- our cores
def archive_clone(repo_dir, ref, dest, prefix):
    """git archive of a clone at ref, plus every submodule at its recorded commit (one tar.gz)."""
    tmp = dest + ".d"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    parts = [os.path.join(tmp, "0.tar")]
    git("archive", "--format=tar", f"--prefix={prefix}/", "-o", parts[0], ref, cwd=repo_dir)
    subs = git("submodule", "status", "--recursive", cwd=repo_dir, out=True)
    for i, line in enumerate(l for l in subs.splitlines() if l.strip()):
        sha, path = line.strip().lstrip("+-U").split()[:2]
        p = os.path.join(tmp, f"{i + 1}.tar")
        git("archive", "--format=tar", f"--prefix={prefix}/{path}/", "-o", p, sha, cwd=os.path.join(repo_dir, path))
        parts.append(p)
    with tarfile.open(dest, "w:gz") as tz:
        for p in parts:
            with tarfile.open(p) as t:
                for m in t.getmembers():
                    tz.addfile(m, t.extractfile(m) if m.isfile() else None)
    shutil.rmtree(tmp)


def do_cores(out, cache, rows, fails):
    d = os.path.join(out, "cores")
    os.makedirs(d, exist_ok=True)
    cores = []
    for m in ("manifest.tsv", "manifest-extras.tsv"):
        p = f"{WORK}/relcores/{m}"
        if not os.path.exists(p):
            fails.append(f"cores: {p} missing (run tools/pp_release_cores.sh first)")
            continue
        for line in open(p):
            if line.strip():
                cores.append(tuple(line.rstrip("\n").split("\t")[:3]))
    cores += HWCORES
    for name, repo, commit in cores:
        try:
            if "libretro-uae" in repo or repo.startswith("local:"):  # our PUAE fork: archived from the clone
                clone = UAE_SRC if "libretro-uae" in repo else repo[6:]
                dest = os.path.join(d, f"{name}-{commit[:12]}.tar.gz")
                if not os.path.exists(dest):
                    archive_clone(clone, commit, dest, f"{name}-{commit[:12]}")
                where = ("BlinkUI's PUAE fork (libretro-uae)" if "libretro-uae" in repo
                         else f"{git('remote', 'get-url', 'origin', cwd=clone, out=True)} {commit} + submodules")
                rows.append((f"cores/{os.path.basename(dest)}", f"{where} @ {git('rev-parse', commit + '^{commit}', cwd=clone, out=True)}", sha256(dest)))
            else:
                owner_repo = urllib.parse.urlparse(repo).path.strip("/").removesuffix(".git")
                url = f"https://codeload.github.com/{owner_repo}/tar.gz/{commit}"
                name_f = f"{name}-{commit[:12]}.tar.gz"
                c = fetch(url, os.path.join(cache, "cores", name_f))
                dst = os.path.join(d, name_f)
                if not os.path.exists(dst):
                    os.link(c, dst)
                rows.append((f"cores/{name_f}", f"{repo} @ {commit}", sha256(dst)))
        except Exception as e:
            fails.append(f"core {name}: {e}")
    log(f"cores: {len(cores)}")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "out", "gpl-source", f"blinkui-gpl-source-pp{PP_TAG}"))
    ap.add_argument("--only", default="paperplane,upstream,debian,cores")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    cache = os.path.join(os.path.dirname(out), "gpl-cache")
    os.makedirs(out, exist_ok=True)
    rows, fails = [], []
    parts = a.only.split(",")
    if "paperplane" in parts: do_paperplane(out, rows)
    if "upstream" in parts: do_upstream(out, cache, rows, fails)
    if "debian" in parts: do_debian(out, cache, rows, fails)
    if "cores" in parts: do_cores(out, cache, rows, fails)
    with open(os.path.join(out, "SOURCES.md"), "w") as f:
        f.write(f"# BlinkUI GPL source bundle (PaperPlaneOS {PP_TAG} base)\n\n"
                "Complete corresponding source for the GPL and other copyleft parts of the BlinkUI image.\n"
                "BlinkUI's own code, build scripts and patches are in the BlinkUI repository.\n"
                "PaperPlaneOS: `git clone paperplane/paperplane-" + PP_TAG + ".bundle paperplane` then see its README\n"
                "(its tools/ fetch the archives in upstream/ and debian/, all listed here with SHA-256).\n\n")
        for p, src, h in sorted(rows):
            f.write(f"- `{p}`  \n  {src}  \n  sha256 `{h}`\n")
        if fails:
            f.write("\n## Not fetched\n" + "".join(f"- {x}\n" for x in fails))
    size = subprocess.run(["du", "-sh", out], capture_output=True, text=True).stdout.split()[0]
    log(f"done: {len(rows)} files, {size} in {out}")
    if fails:
        log(f"{len(fails)} problems (listed in SOURCES.md):")
        for x in fails[:30]:
            log("  " + x)
        sys.exit(1)


if __name__ == "__main__":
    main()
