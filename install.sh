#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Rafael Dantas
#
# Installs the DeepCool AK500S DIGITAL display driver on any Linux distribution
# and makes it start at boot (systemd, OpenRC or runit).
#
#   sudo sh install.sh                  install, enable at boot and start now
#   sudo sh install.sh --uninstall      remove everything (keeps the config file)
#   sudo sh install.sh --init openrc    force an init system (systemd|openrc|runit|none)
#   sudo sh install.sh --no-start       install and enable, but don't start now
#
# Environment:
#   PREFIX   where the program goes (default: /usr/local -> /usr/local/bin)
#   DESTDIR  stage into another root, for packaging (implies --no-start)

set -eu

NAME=deepcool-ak500s
PREFIX=${PREFIX:-/usr/local}
DESTDIR=${DESTDIR:-}
BINDIR="$PREFIX/bin"
CONF=/etc/$NAME.conf
UDEV_RULE=/etc/udev/rules.d/99-$NAME.rules
SYSTEMD_UNIT=/etc/systemd/system/$NAME.service
OPENRC_SCRIPT=/etc/init.d/$NAME

SRC=$(cd "$(dirname "$0")" && pwd)
INIT=""
START=yes
ACTION=install

say()  { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m==> WARNING:\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m==> ERROR:\033[0m %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case "$1" in
        --uninstall) ACTION=uninstall ;;
        --no-start)  START=no ;;
        --init)      shift; INIT=${1:-} ;;
        --init=*)    INIT=${1#--init=} ;;
        -h|--help)   sed -n '5,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *)           die "unknown option: $1 (see --help)" ;;
    esac
    shift
done

[ -n "$DESTDIR" ] && START=no
if [ -z "$DESTDIR" ] && [ "$(id -u)" -ne 0 ]; then
    die "run as root: sudo sh $0"
fi

# --- helpers ---------------------------------------------------------------

detect_init() {
    if [ -d /run/systemd/system ]; then echo systemd
    elif [ -d /run/openrc ] || command -v openrc-run >/dev/null 2>&1; then echo openrc
    elif [ -d /run/runit ] || [ -d /etc/runit ] || command -v runsvdir >/dev/null 2>&1; then echo runit
    else echo none
    fi
}

# runit layouts: Void (/etc/sv + /var/service), Artix (/etc/runit/sv + /run/runit/service)
runit_dirs() {
    if [ -d /etc/runit/sv ]; then
        RUNIT_SV=/etc/runit/sv; RUNIT_ENABLED=/run/runit/service
        [ -d /etc/runit/runsvdir/default ] && RUNIT_ENABLED=/etc/runit/runsvdir/default
    else
        RUNIT_SV=/etc/sv; RUNIT_ENABLED=/var/service
    fi
}

# Install a template, replacing @BINDIR@
install_template() { # mode src dest
    mkdir -p "$(dirname "$DESTDIR$3")"
    sed "s|@BINDIR@|$BINDIR|g" "$2" > "$DESTDIR$3"
    chmod "$1" "$DESTDIR$3"
}

reload_udev() {
    [ -n "$DESTDIR" ] && return 0
    if command -v udevadm >/dev/null 2>&1; then
        udevadm control --reload-rules 2>/dev/null || true
        udevadm trigger --subsystem-match=hidraw 2>/dev/null || true
    fi
}

# --- uninstall -------------------------------------------------------------

if [ "$ACTION" = uninstall ]; then
    say "Stopping and disabling the service"
    if command -v systemctl >/dev/null 2>&1; then
        systemctl disable --now "$NAME.service" 2>/dev/null || true
    fi
    if command -v rc-update >/dev/null 2>&1; then
        rc-service "$NAME" stop 2>/dev/null || true
        rc-update del "$NAME" default 2>/dev/null || true
    fi
    runit_dirs
    if [ -e "$RUNIT_ENABLED/$NAME" ] || [ -L "$RUNIT_ENABLED/$NAME" ]; then
        sv down "$NAME" 2>/dev/null || true
        rm -f "$RUNIT_ENABLED/$NAME"
    fi

    say "Removing files"
    rm -f "$DESTDIR$BINDIR/$NAME" "$DESTDIR$UDEV_RULE" "$DESTDIR$SYSTEMD_UNIT" "$DESTDIR$OPENRC_SCRIPT"
    rm -rf "${DESTDIR}/etc/sv/$NAME" "${DESTDIR}/etc/runit/sv/$NAME"
    command -v systemctl >/dev/null 2>&1 && [ -z "$DESTDIR" ] && systemctl daemon-reload 2>/dev/null || true
    reload_udev
    say "Uninstalled. Your settings were kept in $CONF (delete it if you want)."
    exit 0
fi

# --- install ---------------------------------------------------------------

[ -n "$INIT" ] || INIT=$(detect_init)
case "$INIT" in systemd|openrc|runit|none) ;; *) die "unknown init system: $INIT" ;; esac

command -v python3 >/dev/null 2>&1 || die "python3 not found. Install it with your package manager first."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 6))' || die "Python 3.6 or newer is required."

say "Init system: $INIT"

say "Installing $BINDIR/$NAME"
mkdir -p "$DESTDIR$BINDIR"
# 'install' creates a new file, so SELinux gives it the right context for the target dir
install -m 755 "$SRC/deepcool_ak500s.py" "$DESTDIR$BINDIR/$NAME"

if [ -z "$DESTDIR" ] && [ -e /etc/sysconfig/$NAME ]; then
    warn "Found /etc/sysconfig/$NAME from an older version. Settings now live in $CONF;"
    warn "copy your options there and delete the old file."
fi

if [ -e "$DESTDIR$CONF" ]; then
    say "Keeping your existing $CONF"
else
    say "Installing default settings to $CONF"
    mkdir -p "$DESTDIR/etc"
    install -m 644 "$SRC/config/$NAME.conf" "$DESTDIR$CONF"
fi

if [ -n "$DESTDIR" ] || [ -d /etc/udev ] || command -v udevadm >/dev/null 2>&1; then
    say "Installing udev rule $UDEV_RULE"
    mkdir -p "$(dirname "$DESTDIR$UDEV_RULE")"
    install -m 644 "$SRC/udev/99-$NAME.rules" "$DESTDIR$UDEV_RULE"
    reload_udev
else
    warn "udev not found: skipping the rule. The service runs as root, so it still works."
fi

case "$INIT" in
    systemd)
        say "Installing systemd unit $SYSTEMD_UNIT"
        install_template 644 "$SRC/init/systemd/$NAME.service" "$SYSTEMD_UNIT"
        if [ -z "$DESTDIR" ]; then
            systemctl daemon-reload
            if [ "$START" = yes ]; then
                systemctl enable --now "$NAME.service"
            else
                systemctl enable "$NAME.service"
            fi
        fi
        ;;
    openrc)
        say "Installing OpenRC script $OPENRC_SCRIPT"
        install_template 755 "$SRC/init/openrc/$NAME" "$OPENRC_SCRIPT"
        if [ -z "$DESTDIR" ]; then
            rc-update add "$NAME" default
            [ "$START" = yes ] && rc-service "$NAME" restart
        fi
        ;;
    runit)
        runit_dirs
        say "Installing runit service $RUNIT_SV/$NAME"
        install_template 755 "$SRC/init/runit/run" "$RUNIT_SV/$NAME/run"
        if [ -z "$DESTDIR" ]; then
            mkdir -p "$RUNIT_ENABLED"
            ln -sfn "$RUNIT_SV/$NAME" "$RUNIT_ENABLED/$NAME"   # runsvdir starts it within ~5 s
        fi
        ;;
    none)
        warn "No supported init system found. Start it yourself at boot with:"
        warn "  $BINDIR/$NAME --config $CONF"
        ;;
esac

if [ -z "$DESTDIR" ] && command -v selinuxenabled >/dev/null 2>&1 && selinuxenabled; then
    say "Restoring SELinux labels"
    restorecon -F "$BINDIR/$NAME" "$CONF" "$UDEV_RULE" "$SYSTEMD_UNIT" 2>/dev/null || true
    if [ "$START" = yes ] && [ "$INIT" = systemd ]; then
        systemctl restart "$NAME.service"   # pick up the new labels
    fi
fi

[ -n "$DESTDIR" ] && { say "Staged into $DESTDIR"; exit 0; }

echo
if "$BINDIR/$NAME" --config /dev/null --list; then :; else
    warn "Display not detected. Check that its USB cable is on an internal USB 2.0 header."
fi
echo
if [ "$INIT" != none ]; then
    say "Done. The display will start automatically every time the PC boots."
else
    say "Done."
fi
say "Settings: $CONF"
case "$INIT" in
    systemd) say "Status: systemctl status $NAME    Logs: journalctl -u $NAME -f" ;;
    openrc)  say "Status: rc-service $NAME status   Logs: /var/log/$NAME.log" ;;
    runit)   say "Status: sv status $NAME" ;;
esac
