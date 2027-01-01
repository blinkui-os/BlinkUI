#!/bin/sh
# MinUI as PaperPlane's frontend (docs/PLAN-paperplane-minui.md step 2).
# PaperPlane's /lib/paperplane/boot.sh runs this. Exit 0 = done (we write the request first),
# 78 = cannot run (reason shown in PaperPlane's text menu), anything else = restart (3 tries).
# MinUI is 32-bit: PaperPlane builds of minui/minarch/keymon/libmsettings in /frontend/minui,
# armhf runtime (our Mesa + SDL2) in /usr/lib/arm-linux-gnueabihf, cores/paks from rg35xxplus .system.
. "$PAPERPLANE_LIB/common.sh"
PATH=/sbin:/bin:/usr/sbin:/usr/bin

cannot() { printf '%s\n' "$1" >"$FRONTEND_REASON"; note "minui: $1"; exit 78; }

mount_games || cannot "GAMES partition would not mount"
SD=/mnt/sdcard
grep -q " $SD " /proc/mounts || mount --bind "${PAPERPLANE_GAMES:-/mnt/games}" "$SD" ||
    cannot "could not bind GAMES on $SD"

export PLATFORM=rg35xxplus
export RGXX_MODEL=RG28xx    # stock launch.sh reads this from dmenu.bin; MinUI crashes (NULL strncasecmp) without it
export SDCARD_PATH=$SD
export BIOS_PATH=$SD/Bios SAVES_PATH=$SD/Saves
export SYSTEM_PATH=$SD/.system/$PLATFORM
export CORES_PATH=$SYSTEM_PATH/cores
export USERDATA_PATH=$SD/.userdata/$PLATFORM
export SHARED_USERDATA_PATH=$SD/.userdata/shared
export LOGS_PATH=$USERDATA_PATH/logs
export DATETIME_PATH=$SHARED_USERDATA_PATH/datetime.txt
export HDMI_EXPORT_PATH=/tmp/hdmi_export.sh


FM=/frontend/minui
# release images keep every core on SYSTEM-A; dev images (no $FM/cores) use .system/<platform>/cores on GAMES
[ -d "$FM/cores" ] && export CORES_PATH=$FM/cores
# ours first: .system/<platform>/bin and lib hold the stock-OS builds (Mali fbdev SDL2)
export PATH=$FM/bin:$SYSTEM_PATH/bin:$PATH
export LD_LIBRARY_PATH=$FM/lib:/usr/lib/arm-linux-gnueabihf:$SYSTEM_PATH/lib
# dev-only {  (lines up to "} dev-only" are cut from release images by tools/pp_minui_image.sh)
# dev hook: test builds on GAMES win without rewriting SYSTEM-A (empty/absent = normal boot)
DEV=$USERDATA_PATH/pp-dev
[ -d "$DEV/bin" ] && export PATH=$DEV/bin:$PATH
[ -d "$DEV/lib" ] && export LD_LIBRARY_PATH=$DEV/lib:$LD_LIBRARY_PATH
[ -f "$DEV/env.sh" ] && . "$DEV/env.sh"
# } dev-only
export SDL_VIDEODRIVER=KMSDRM SDL_AUDIODRIVER=alsa
export SDL_RENDER_DRIVER=opengles2   # SDL's desktop "opengl" renderer rejects MinUI's BGRA textures on Panfrost
# old cores (gpsp, picodrive, pcsx_rearmed, fbneo, mame2003+) want an executable stack; glibc 2.41
# refuses that on dlopen unless forced (device-tested 2026-12-29)
export GLIBC_TUNABLES=glibc.rtld.execstack=2
export MALLOC_ARENA_MAX=1 MESA_SHADER_CACHE_DISABLE=true MESA_DISK_CACHE_MULTI_FILE=false

mkdir -p "$LOGS_PATH" "$SHARED_USERDATA_PATH/.minui"
: >"$HDMI_EXPORT_PATH"
echo performance >/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null
# clock: the pcf8563 RTC keeps time across power-off (own battery); Tools > Clock writes it (hwclock -w).
# Never set = 2022 or older: leave the system clock alone.
[ -e /dev/rtc0 ] && hwclock -u -s 2>/dev/null
# status LED on while charging (green:power stays on as PaperPlane leaves it)
echo battery-charging >/sys/class/leds/green:status/trigger 2>/dev/null

mv -f "$LOGS_PATH/pp-start.txt" "$LOGS_PATH/pp-start.prev.txt" 2>/dev/null   # a reboot keeps the last run's log
echo "== $(date) uptime $(cut -d' ' -f1 /proc/uptime)" >"$LOGS_PATH/pp-start.txt"

# GPU (panfrost) is a module on PaperPlane; pp-menu loads it itself, so do the same (~30 ms)
if [ ! -e /dev/dri/renderD128 ]; then
    K=/lib/modules/$(uname -r)/kernel/drivers/gpu/drm
    for m in drm_shmem_helper.ko scheduler/gpu-sched.ko panfrost/panfrost.ko; do
        insmod "$K/$m" 2>>"$LOGS_PATH/pp-start.txt"
    done
    i=0; while [ ! -e /dev/dri/renderD128 ] && [ $i -lt 20 ]; do sleep 0.05; i=$((i+1)); done
fi
echo "gpu ready uptime $(cut -d' ' -f1 /proc/uptime)" >>"$LOGS_PATH/pp-start.txt"

# image skeleton (paks + cores for the GLES systems, empty Roms folders) onto GAMES, once per new image:
# copy only, never delete, so the user's own files and test cores stay
if [ -f "$FM/skel.stamp" ] && ! cmp -s "$FM/skel.stamp" "$USERDATA_PATH/pp-skel.stamp"; then
    # first start of a new card or image: copying ~270 MB takes a while, say so on the console
    printf '\033[0m\033[2J\033[H\n BlinkUI: setting up the card...\n This takes a minute on the first start.\n' >/dev/tty1 2>/dev/null
    for e in "$FM/skel"/* "$FM/skel"/.[!.]*; do [ -e "$e" ] && cp -R "$e" "$SD/"; done
    # PaperPlane's first-boot setup also makes its own folders (Roms/gba, psx, megadrive..., States, Screenshots,
    # Update): remove them while EMPTY so the card shows BlinkUI's folders only. Never deletes a file.
    # (rmdir only removes empty folders; two levels: Roms/gba/boxart, Roms/gba)
    for d in "$SD"/Roms/*/ "$SD/States/" "$SD/Screenshots/" "$SD/Update/"; do
        case "$d" in *"("*")/") continue;; esac
        [ -d "$d" ] || continue
        for sub in "$d"*/; do [ -d "$sub" ] && rmdir "$sub" 2>/dev/null; done
        rmdir "$d" 2>/dev/null
    done
    cp "$FM/skel.stamp" "$USERDATA_PATH/pp-skel.stamp"; sync
    printf '\033[2J\033[H' >/dev/tty1 2>/dev/null   # clear the message: the console shows between menu and game
    echo "skel copied uptime $(cut -d' ' -f1 /proc/uptime)" >>"$LOGS_PATH/pp-start.txt"
fi

# checked only after the skeleton copy: on a brand-new card the copy is what puts .system there
[ -d "$SYSTEM_PATH/cores" ] || cannot "BlinkUI files missing on GAMES (.system): rewrite the image or copy them back"

# volume/brightness/menu keys (stock MinUI.pak launch.sh starts it; we replace that script)
pidof keymon.elf >/dev/null || keymon.elf >/dev/null 2>&1 &

# auto.sh (stock TF1 bind mounts) is skipped: there is no TF1 here.

# card 2 (slot 2 = mmcblk1, docs/PLAN-paperplane-parity.md round 1): mounted inside card 1 at $SD/.card2 so
# minui merges its Roms folders with ours. Largest FAT32/exFAT partition wins. Read-only unless it carries
# our marker (.minui-card2, written by Tools > Set up card 2), so an unknown card is never written to.
# /tmp/card2 = ready | unmarked (absent = no usable card). Costs nothing when slot 2 is empty.
card2() {
    C2=$SD/.card2; rm -f /tmp/card2
    [ -e /sys/block/mmcblk1 ] || return 0
    parts=$(for p in /sys/block/mmcblk1/mmcblk1p* /sys/block/mmcblk1; do
        [ -e "$p/size" ] && echo "$(cat "$p/size") ${p##*/}"; done | sort -rn | cut -d' ' -f2)
    mkdir -p "$C2"
    for p in $parts; do
        mount -t vfat -o ro,noatime,utf8,iocharset=ascii "/dev/$p" "$C2" 2>/dev/null && break
        grep -qw exfat /proc/filesystems ||
            insmod "/lib/modules/$(uname -r)/kernel/fs/exfat/exfat.ko" 2>/dev/null
        mount -t exfat -o ro,noatime,iocharset=utf8 "/dev/$p" "$C2" 2>/dev/null && break
    done
    grep -q " $C2 " /proc/mounts || { echo "card2: nothing mountable ($parts)" >>"$LOGS_PATH/pp-start.txt"; return 0; }
    if [ -f "$C2/.minui-card2" ]; then
        mount -o remount,rw "$C2" && echo ready >/tmp/card2
    else
        echo unmarked >/tmp/card2
    fi
    echo "card2: /dev/$p $(cat /tmp/card2) uptime $(cut -d' ' -f1 /proc/uptime)" >>"$LOGS_PATH/pp-start.txt"
}
card2

# dev-only {
# hdmi-strip plan step 5 (opt-in: touch .userdata/rg35xxplus/pp-trace): every 3 s note which programs, libraries
# and open files are in use (maps, exe, fds of every process) -> logs/pp-used.txt, rewritten each pass so a
# hard power-off keeps it. Used to decide what Part B may drop from /frontend/paperplane and /usr/lib.
if [ -f "$USERDATA_PATH/pp-trace" ]; then
    ( U=/tmp/pp-used; : >$U
      while :; do
          for p in /proc/[0-9]*; do
              readlink $p/exe; grep -o '/[^ ]*$' $p/maps
              for f in $p/fd/*; do readlink $f; done
          done 2>/dev/null | grep '^/' | grep -v -E '^/(proc|dev|sys|tmp)/' >>$U
          sort -u $U -o $U; cp $U "$LOGS_PATH/pp-used.txt"; sleep 3
      done ) &
fi
# } dev-only

# HDMI (parity plan round 3): checked before the menu and before each game. Plugged in = SDL draws on
# the TV only (SDL_KMSDRM_CONNECTOR, our SDL patch / PaperPlane's SDL for minarch64), sound to the TV
# (audio hub modules, loaded once, as pp-menu does; PP_ALSA_PCM routes ALSA's default to pp_hdmi_mix).
# /tmp/pp_hdmi tells minui/keymon which screen this run uses (1280x720 layout, no rotation); minui
# quits when the cable changes and this loop starts it again.
HDMI_ST=/sys/class/drm/card0-HDMI-A-1/status
# hdmi-strip plan step 1: every cable change is logged with what step 3 needs to fix HDMI
# (connector state, TV modes, ALSA cards, sound route, last kernel HDMI/audio-hub lines)
hdmi_log() {
    D=${HDMI_ST%/status}
    { echo "hdmi $1: status=$(cat $D/status 2>/dev/null) enabled=$(cat $D/enabled 2>/dev/null)" \
        "modes=$(tr '\n' ' ' <$D/modes 2>/dev/null) conn=${SDL_KMSDRM_CONNECTOR:-builtin}" \
        "pcm=${PP_ALSA_PCM:-pp_mix} uptime $(cut -d' ' -f1 /proc/uptime)"
      sed 's/^/  alsa: /' /proc/asound/cards 2>/dev/null
      dmesg 2>/dev/null | grep -i -E 'hdmi|ahub|sunxi-drm|drm.*connector' | tail -6 | sed 's/^/  kmsg: /'
    } >>"$LOGS_PATH/pp-start.txt"
}
hdmi_env() {
    # the kernel line has video=HDMI-A-1:d (port forced off): "detect" = check the real cable (as pp-menu does)
    echo detect >$HDMI_ST 2>/dev/null
    if [ "$(cat $HDMI_ST 2>/dev/null)" = connected ]; then
        if ! grep -q '\[HDMI' /proc/asound/cards 2>/dev/null; then
            K=/lib/modules/$(uname -r)/kernel/sound/soc/sunxi_v2
            for m in snd_soc_sunxi_ahub_dam snd_soc_sunxi_ahub snd_soc_sunxi_machine; do
                insmod "$K/$m.ko" 2>>"$LOGS_PATH/pp-start.txt"; done
            i=0; while ! grep -q '\[HDMI' /proc/asound/cards && [ $i -lt 20 ]; do sleep 0.05; i=$((i+1)); done
        fi
        export SDL_KMSDRM_CONNECTOR=HDMI-A-1
        if grep -q '\[HDMI' /proc/asound/cards; then export PP_ALSA_PCM=pp_hdmi_mix; else unset PP_ALSA_PCM; fi
        [ "$(cat /tmp/pp_hdmi 2>/dev/null)" = 1 ] || hdmi_log on
        echo 1 >/tmp/pp_hdmi
    else
        unset SDL_KMSDRM_CONNECTOR PP_ALSA_PCM
        [ "$(cat /tmp/pp_hdmi 2>/dev/null)" = 1 ] && hdmi_log off
        echo 0 >/tmp/pp_hdmi
    fi
}

EXEC_PATH=/tmp/minui_exec
NEXT_PATH=/tmp/next
touch "$EXEC_PATH" && sync
while [ -f "$EXEC_PATH" ]; do
    hdmi_env
    minui.elf >"$LOGS_PATH/minui.txt" 2>&1
    rc=$?
    echo "minui rc=$rc uptime $(cut -d' ' -f1 /proc/uptime)" >>"$LOGS_PATH/pp-start.txt"
    date +'%F %T' >"$DATETIME_PATH"
    sync
    [ "$rc" -eq 0 ] || exit "$rc"          # crash: let PaperPlane restart or show its menu
    if [ -f "$NEXT_PATH" ]; then
        hdmi_env
        echo "game: hdmi=$(cat /tmp/pp_hdmi) pcm=${PP_ALSA_PCM:-pp_mix} $(grep -o 'Emus/[^/]*/[^/]*\.pak' "$NEXT_PATH" | head -1) uptime $(cut -d' ' -f1 /proc/uptime)" >>"$LOGS_PATH/pp-start.txt"
        . "$NEXT_PATH"
        echo "game rc=$? uptime $(cut -d' ' -f1 /proc/uptime)" >>"$LOGS_PATH/pp-start.txt"
        rm -f "$NEXT_PATH"
        date +'%F %T' >"$DATETIME_PATH"
        sync
    fi
done

# MinUI's power-off removed $EXEC_PATH: hand power-off to PaperPlane (shutdown.sh syncs)
sync; umount "$SD/.card2" 2>/dev/null
echo poweroff >"$REQUEST_FILE"
sync
exit 0
