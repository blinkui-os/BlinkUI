"""Update card for BlinkUI Companion: writes a new BlinkUI version onto the card WITHOUT touching your games.

The card has: sector 0 (partition table, lists GAMES), p1 BOOT, p2 SYSTEM-A, p4 SYSTEM-B (spare), p3 GAMES.
A release image holds sector 0 + BOOT + SYSTEM-A only. We write image sectors 1 .. end of p2 and never
sector 0 (the image's table has no GAMES entry) nor anything from p4 on, so GAMES and saves stay as they are.
Refuses unless the card's p1/p2/p4 are exactly where the image says and GAMES starts after them.

The writing itself runs as a separate, elevated process (`python update_card.py --write DEVICE IMAGE PROGRESS`),
started with the OS's own admin prompt; progress goes to a small JSON file the helper reads.
"""
import hashlib, json, lzma, os, shutil, struct, subprocess, sys, tempfile, time, urllib.request

SECTOR = 512
# Set at publish time: "owner/repo" of the public GitHub repo. Empty = update check switched off.
RELEASE_REPO = "blinkui-os/BlinkUI"


# ---------- partition tables ----------
def mbr_parts(sector0):
    if len(sector0) < 512 or sector0[510:512] != b"\x55\xaa":
        raise ValueError("no partition table")
    out = {}
    for i in range(4):
        e = sector0[446 + 16 * i: 462 + 16 * i]
        start, size = struct.unpack("<II", e[8:16])
        if size:
            out[i + 1] = (e[4], start, size)
    return out


def write_range(img_parts, img_sectors):
    """(first, last) sector to write: 1 .. end of SYSTEM-A (p2), within the image."""
    if 1 not in img_parts or 2 not in img_parts:
        raise ValueError("this image does not look like a BlinkUI release (no BOOT/SYSTEM-A)")
    end = img_parts[2][1] + img_parts[2][2] - 1
    if img_sectors - 1 < end:
        raise ValueError("the image file is shorter than its SYSTEM-A partition (damaged download?)")
    return 1, end


def check_layout(img_parts, card_parts, last):
    for p in (1, 2, 4):
        if p in img_parts and img_parts[p][1:] != card_parts.get(p, (0, 0, 0))[1:]:
            raise ValueError(f"the card's partition {p} is not where this version expects it: update by re-flashing instead "
                             "(back up saves first)")
    g = card_parts.get(3)
    if not g:
        raise ValueError("no GAMES partition on this card (turn it on in the device once first)")
    if g[1] <= last:
        raise ValueError("GAMES starts inside the area to write: refusing")


# ---------- which disk is the card on (no admin needed) ----------
def find_disk(card):
    """{device, name, size, detail} of the whole disk that holds the card folder, or raise."""
    if sys.platform.startswith("linux"):
        src = None
        with open("/proc/mounts") as f:
            best = ""
            for line in f:
                dev, mnt = line.split()[:2]
                mnt = mnt.replace("\\040", " ")
                if os.path.realpath(card).startswith(mnt) and len(mnt) > len(best):
                    best, src = mnt, dev
        if not src or not src.startswith("/dev/"):
            raise ValueError("could not find the card's disk")
        part = os.path.basename(os.path.realpath(src))
        parent = os.path.basename(os.path.dirname(os.path.realpath(f"/sys/class/block/{part}")))
        if parent == "block":
            raise ValueError("the card folder is not on a partitioned disk")
        size = int(open(f"/sys/class/block/{parent}/size").read()) * SECTOR
        model = ""
        for k in ("device/model", "device/name"):
            try:
                model = open(f"/sys/class/block/{parent}/{k}").read().strip()
                break
            except OSError:
                pass
        removable = open(f"/sys/class/block/{parent}/removable").read().strip() == "1"
        system = False
        with open("/proc/mounts") as f:
            for line in f:
                dev, mnt = line.split()[:2]
                if os.path.realpath(dev).startswith(f"/dev/{parent}") and not mnt.startswith(("/media/", "/run/media/", "/mnt/")):
                    system = True  # holds /, /boot, /home... : never the SD card
        return {"device": f"/dev/{parent}", "system": system, "name": model or parent, "size": size, "removable": removable, "partition": src}
    if sys.platform == "darwin":
        import plistlib
        info = plistlib.loads(subprocess.check_output(["diskutil", "info", "-plist", card]))
        whole = info.get("ParentWholeDisk") or info["DeviceIdentifier"]
        winfo = plistlib.loads(subprocess.check_output(["diskutil", "info", "-plist", whole]))
        boot = plistlib.loads(subprocess.check_output(["diskutil", "info", "-plist", "/"]))
        system = (boot.get("ParentWholeDisk") or boot.get("DeviceIdentifier")) == whole  # built-in SD readers report Internal, so only the boot disk is refused
        return {"device": f"/dev/r{whole}", "system": system, "name": winfo.get("MediaName", whole), "size": winfo.get("TotalSize", 0),
                "removable": bool(winfo.get("Removable") or winfo.get("RemovableMedia") or not winfo.get("Internal", True)),
                "partition": info["DeviceIdentifier"], "whole": whole}
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        letter = os.path.splitdrive(os.path.realpath(card))[0].rstrip("\\")
        h = k32.CreateFileW(f"\\\\.\\{letter}", 0, 3, None, 3, 0, None)
        if h == -1:
            raise ValueError("could not open the card's drive")

        class SDN(ctypes.Structure):
            _fields_ = [("DeviceType", wintypes.DWORD), ("DeviceNumber", wintypes.DWORD), ("PartitionNumber", wintypes.DWORD)]
        sdn, ret = SDN(), wintypes.DWORD()
        ok = k32.DeviceIoControl(h, 0x2D1080, None, 0, ctypes.byref(sdn), ctypes.sizeof(sdn), ctypes.byref(ret), None)
        k32.CloseHandle(h)
        if not ok:
            raise ValueError("Windows would not say which disk the card is on")
        dev = f"\\\\.\\PhysicalDrive{sdn.DeviceNumber}"
        h = k32.CreateFileW(dev, 0, 3, None, 3, 0, None)
        length = ctypes.c_longlong()
        k32.DeviceIoControl(h, 0x7405C, None, 0, ctypes.byref(length), 8, ctypes.byref(ret), None)
        k32.CloseHandle(h)
        removable = k32.GetDriveTypeW(letter + "\\") == 2
        sysl = os.environ.get("SystemDrive", "C:")
        hs = k32.CreateFileW(f"\\\\.\\{sysl}", 0, 3, None, 3, 0, None)
        sys_sdn = SDN()
        system = False
        if hs != -1:
            if k32.DeviceIoControl(hs, 0x2D1080, None, 0, ctypes.byref(sys_sdn), ctypes.sizeof(sys_sdn), ctypes.byref(ret), None):
                system = sys_sdn.DeviceNumber == sdn.DeviceNumber
            k32.CloseHandle(hs)
        return {"device": dev, "system": system, "name": f"Disk {sdn.DeviceNumber} ({letter})", "size": length.value, "removable": removable,
                "partition": letter, "number": sdn.DeviceNumber}
    raise ValueError("this system is not supported for Update card")


# ---------- images ----------
def prepare_image(path, progress=None):
    """Path of a plain .img (unpacks .img.xz to a temp file) and its sha256 check result."""
    want = None
    for cand in (path + ".sha256", os.path.splitext(path)[0] + ".sha256"):
        if os.path.exists(cand):
            want = open(cand).read().split()[0].lower()
            break
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    if want and h.hexdigest() != want:
        raise ValueError("the image does not match its .sha256 file: download it again")
    if path.endswith(".xz"):
        out = os.path.join(tempfile.gettempdir(), os.path.basename(path)[:-3])
        with lzma.open(path) as src, open(out, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 22)
        path = out
    return path, bool(want)


def latest_release():
    if not RELEASE_REPO:
        return None
    req = urllib.request.Request(f"https://api.github.com/repos/{RELEASE_REPO}/releases/latest",
                                 headers={"User-Agent": "BlinkUI-Companion", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.load(r)
    assets = {a["name"]: a["browser_download_url"] for a in j.get("assets", [])}
    img = next((n for n in assets if n.endswith(".img.xz")), None)
    return {"tag": j.get("tag_name", ""), "name": j.get("name", ""), "notes": j.get("body", ""), "url": j.get("html_url", ""),
            "image": assets.get(img), "sha256": assets.get(img + ".sha256") if img else None, "image_name": img}


def version_tuple(v):
    import re
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3]) or (0,)


# ---------- saves backup ----------
def backup(card, dest_root):
    """Copy saves, save states, settings, your collections and BIOS to the PC. Returns the folder."""
    stamp = time.strftime("%Y-%m-%d %H%M")
    dest = os.path.join(dest_root, f"BlinkUI backup {stamp}")
    n = 0
    for part in ("Saves", ".userdata", "Collections", "Bios"):
        src = os.path.join(card, part)
        if not os.path.isdir(src):
            continue
        for r, ds, fs in os.walk(src):
            if part == "Bios":
                ds[:] = [d for d in ds if d != "PPSSPP"]  # shipped with BlinkUI, large
            for f in fs:
                s = os.path.join(r, f)
                d = os.path.join(dest, os.path.relpath(s, card))
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copy2(s, d)
                n += 1
    if not n:
        os.makedirs(dest, exist_ok=True)
    return dest, n


# ---------- the elevated writer ----------
def _progress(pf, **kw):
    tmp = pf + ".tmp"
    with open(tmp, "w") as f:
        json.dump(kw, f)
    os.replace(tmp, pf)


def _win_lock_volumes(disk_number):
    """Lock + dismount every volume on the disk (Windows refuses raw writes to mounted areas)."""
    import ctypes, string
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    handles = []
    mask = k32.GetLogicalDrives()
    for i, c in enumerate(string.ascii_uppercase):
        if not mask >> i & 1:
            continue
        h = k32.CreateFileW(f"\\\\.\\{c}:", 0xC0000000, 3, None, 3, 0, None)
        if h == -1:
            continue

        class SDN(ctypes.Structure):
            _fields_ = [("DeviceType", wintypes.DWORD), ("DeviceNumber", wintypes.DWORD), ("PartitionNumber", wintypes.DWORD)]
        sdn, ret = SDN(), wintypes.DWORD()
        if k32.DeviceIoControl(h, 0x2D1080, None, 0, ctypes.byref(sdn), ctypes.sizeof(sdn), ctypes.byref(ret), None) \
                and sdn.DeviceNumber == disk_number:
            if not k32.DeviceIoControl(h, 0x90018, None, 0, None, 0, ctypes.byref(ret), None):  # FSCTL_LOCK_VOLUME
                raise RuntimeError(f"drive {c}: is in use (close any windows or programs using the card)")
            k32.DeviceIoControl(h, 0x90020, None, 0, None, 0, ctypes.byref(ret), None)  # FSCTL_DISMOUNT_VOLUME
            handles.append(h)
        else:
            k32.CloseHandle(h)
    return handles


def write_card(device, image, pf, allow_file=False):
    """Runs elevated. Checks the layout, writes sectors 1..end of p2, reads back and compares."""
    try:
        _progress(pf, phase="checking", done=0, total=0)
        if os.path.isfile(device) and not allow_file:
            raise ValueError("not a disk")
        with open(image, "rb") as f:
            img0 = f.read(SECTOR)
        img_size = os.path.getsize(image)
        ip = mbr_parts(img0)
        first, last = write_range(ip, img_size // SECTOR)
        locks = []
        if os.name == "nt":
            locks = _win_lock_volumes(int(device.rsplit("PhysicalDrive", 1)[1]))
        fd = os.open(device, os.O_RDWR | getattr(os, "O_BINARY", 0) | getattr(os, "O_SYNC", 0))
        try:
            card0 = os.pread(fd, SECTOR, 0) if hasattr(os, "pread") else (os.lseek(fd, 0, 0), os.read(fd, SECTOR))[1]
            check_layout(ip, mbr_parts(card0), last)
            total = (last - first + 1) * SECTOR
            chunk = 4 << 20
            h_img = hashlib.sha256()
            with open(image, "rb") as f:
                f.seek(first * SECTOR)
                os.lseek(fd, first * SECTOR, 0)
                done = 0
                while done < total:
                    b = f.read(min(chunk, total - done))
                    if len(b) % SECTOR:
                        b += bytes(SECTOR - len(b) % SECTOR)
                    os.write(fd, b)
                    h_img.update(b)
                    done += len(b)
                    _progress(pf, phase="writing", done=done, total=total)
            os.fsync(fd)
            _progress(pf, phase="verifying", done=0, total=total)
            h_card = hashlib.sha256()
            os.lseek(fd, first * SECTOR, 0)
            done = 0
            while done < total:
                b = os.read(fd, min(chunk, total - done))
                if not b:
                    break
                h_card.update(b)
                done += len(b)
                _progress(pf, phase="verifying", done=done, total=total)
            if h_card.digest() != h_img.digest():
                raise RuntimeError("what was read back does not match the image: try another card reader, then update again")
            after0 = os.pread(fd, SECTOR, 0) if hasattr(os, "pread") else (os.lseek(fd, 0, 0), os.read(fd, SECTOR))[1]
            if after0 != card0:
                raise RuntimeError("the partition table changed (it should not): do not use the card, ask for help")
        finally:
            os.close(fd)
            if os.name == "nt":
                import ctypes
                for h in locks:
                    ctypes.windll.kernel32.CloseHandle(h)
        _progress(pf, phase="done", done=total, total=total)
    except Exception as e:
        _progress(pf, phase="error", error=str(e))


def start_elevated_write(disk, image):
    """Start the writer with the OS admin prompt. Returns the progress file path."""
    pf = os.path.join(tempfile.gettempdir(), f"blinkui-update-{os.getpid()}.json")
    _progress(pf, phase="waiting", note="Waiting for you to allow it (admin prompt)...")
    me = os.path.abspath(__file__)
    args = [me, "--write", disk["device"], image, pf]
    if sys.platform.startswith("linux"):
        # unmount the card's partitions first (as the user), then write as root
        for line in open("/proc/mounts"):
            dev = line.split()[0]
            if dev.startswith(disk["device"]):
                subprocess.run(["udisksctl", "unmount", "-b", dev], capture_output=True)
        subprocess.Popen(["pkexec", sys.executable] + args)
    elif sys.platform == "darwin":
        subprocess.run(["diskutil", "unmountDisk", disk["whole"]], capture_output=True)
        cmd = " ".join("'" + a.replace("'", "'\\''") + "'" for a in [sys.executable] + args)
        subprocess.Popen(["osascript", "-e", f'do shell script "{cmd}" with administrator privileges'])
    elif os.name == "nt":
        import ctypes
        params = " ".join(f'"{a}"' for a in args)
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 0)
        if r <= 32:
            _progress(pf, phase="error", error="Windows did not start the update (admin prompt refused?)")
    return pf


if __name__ == "__main__" and len(sys.argv) >= 5 and sys.argv[1] == "--write":
    write_card(sys.argv[2], sys.argv[3], sys.argv[4], allow_file="--test-file" in sys.argv)
