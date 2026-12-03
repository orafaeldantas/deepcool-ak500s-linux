#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Rafael Dantas
# https://github.com/orafaeldantas/deepcool-ak500s-linux
"""
deepcool-ak500s — Linux userspace driver for the status display of the
DeepCool AK500S DIGITAL CPU cooler (and its AK DIGITAL siblings).

It needs nothing but the Python 3 standard library: it finds the display
through sysfs and writes HID reports straight to /dev/hidrawN.

Protocol (64-byte HID output report, see docs/protocol.md):

    D0     16        report ID (not sent by "DIGITAL SE" units: all bytes shift by -1)
    D1     170       status bar animation (init sequence)
           19        temperature mode, °C
           35        temperature mode, °F
           76        CPU usage mode, %
    D2     1..10     status bar level
    D3..D5 0..9      digits (hundreds, tens, units)
    D6     1         alarm on

Protocol mapping by the deepcool-digital-linux project (Nortank12, GPL-3.0).
"""

import argparse
import glob
import os
import signal
import sys
import time

__version__ = "1.0.0"

VENDOR_ID = 0x3633  # DeepCool

# Models that share this protocol. Only the AK500S has been tested with this driver.
SUPPORTED_MODELS = {
    0x0004: "AK500S DIGITAL / DIGITAL SE",
    0x0001: "AK400 DIGITAL / DIGITAL SE",
    0x0002: "AK620 DIGITAL / DIGITAL SE",
    0x0003: "AK500 DIGITAL",
}

REPORT_ID = 16
PACKET_SIZE = 64
MODE_INIT = 170
MODE_TEMP_C = 19
MODE_TEMP_F = 35
MODE_USAGE = 76

DEFAULT_ALARM_C = 90
DEFAULT_ALARM_F = 194
AUTO_INTERVAL = 5.0  # seconds per screen in "auto" mode

DEFAULT_CONFIG = "/etc/deepcool-ak500s.conf"

# Temperature sensors, best first. (hwmon driver name, preferred labels)
# Tdie is preferred over Tctl because Tctl carries an offset on some Ryzen CPUs.
CPU_HWMON_DRIVERS = ("k10temp", "zenpower", "coretemp", "asusec")
CPU_TEMP_LABELS = ("Tdie", "Tctl", "Package id 0")

_running = True


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


# ---------------------------------------------------------------------------
# Device discovery
# ---------------------------------------------------------------------------

def _usb_product(hid_sysfs):
    """Walks up sysfs until it finds the USB device's 'product' string."""
    path = os.path.realpath(hid_sysfs)
    for _ in range(6):
        product = _read(os.path.join(path, "product"))
        if product is not None:
            return product
        path = os.path.dirname(path)
    return None


def parse_hid_id(value):
    """'0003:00003633:00000004' -> (0x3633, 0x0004); None if malformed."""
    try:
        _bus, vid, pid = value.split(":")
        return int(vid, 16), int(pid, 16)
    except (AttributeError, ValueError):
        return None


def find_device(sysfs_root="/sys/class/hidraw"):
    """Returns (devnode, product_name, pid) of the first supported display, or (None, None, None)."""
    for node in sorted(glob.glob(os.path.join(sysfs_root, "hidraw*"))):
        uevent = _read(os.path.join(node, "device", "uevent")) or ""
        fields = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
        ids = parse_hid_id(fields.get("HID_ID"))
        if ids and ids[0] == VENDOR_ID and ids[1] in SUPPORTED_MODELS:
            product = _usb_product(os.path.join(node, "device")) or fields.get("HID_NAME", "")
            return "/dev/" + os.path.basename(node), product, ids[1]
    return None, None, None


def is_se_variant(product):
    """DIGITAL SE units report a name like 'A400' instead of 'AK400' and omit the report ID."""
    return not (product or "").upper().startswith("AK")


# ---------------------------------------------------------------------------
# Sensors
# ---------------------------------------------------------------------------

def find_temp_sensor(hwmon_root="/sys/class/hwmon"):
    """Returns (path to a *_input file in millidegrees, description) or (None, None)."""
    fallback = None
    for hw in sorted(glob.glob(os.path.join(hwmon_root, "hwmon*"))):
        name = _read(os.path.join(hw, "name"))
        if name not in CPU_HWMON_DRIVERS:
            continue
        labels = {}
        for label_file in glob.glob(os.path.join(hw, "temp*_label")):
            labels[_read(label_file)] = label_file[: -len("_label")] + "_input"
        for wanted in CPU_TEMP_LABELS:
            if wanted in labels:
                return labels[wanted], "{}/{}".format(name, wanted)
        if fallback is None and os.path.exists(os.path.join(hw, "temp1_input")):
            fallback = (os.path.join(hw, "temp1_input"), name + "/temp1")
    if fallback:
        return fallback
    for tz in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        kind = _read(os.path.join(tz, "type"))
        if kind in ("x86_pkg_temp", "cpu-thermal", "cpu_thermal"):
            return os.path.join(tz, "temp"), "thermal/" + kind
    return None, None


def read_temp(path, fahrenheit):
    raw = _read(path) if path else None
    if raw is None:
        return 0
    try:
        celsius = int(raw) / 1000.0
    except ValueError:
        return 0
    value = celsius * 9 / 5 + 32 if fahrenheit else celsius
    return max(0, min(999, int(round(value))))


def cpu_times(stat_path="/proc/stat"):
    """Returns (total, idle) jiffies from the aggregate 'cpu' line."""
    with open(stat_path) as f:
        fields = [int(x) for x in f.readline().split()[1:]]
    idle = fields[3] + (fields[4] if len(fields) > 4 else 0)  # idle + iowait
    return sum(fields[:8]), idle  # guest time is already counted in user


def usage_between(before, after):
    total = after[0] - before[0]
    idle = after[1] - before[1]
    if total <= 0:
        return 0
    return max(0, min(100, int(round(100.0 * (total - idle) / total))))


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------

def digits(value):
    value = max(0, min(999, int(value)))
    return value // 100, value % 100 // 10, value % 10


def status_bar(usage):
    """1..10 segments from CPU load (1 segment under 15 %)."""
    if usage < 15:
        return 1
    return max(1, min(10, int(usage / 10.0 + 0.5)))


def build_packet(mode, value=0, usage=0, alarm=False):
    data = bytearray(PACKET_SIZE)
    data[0] = REPORT_ID
    data[1] = mode
    if mode != MODE_INIT:
        data[2] = status_bar(usage)
        data[3], data[4], data[5] = digits(value)
        data[6] = 1 if alarm else 0
    return data


def encode(packet, se_mode):
    """SE units don't take the report ID: every byte moves one position left."""
    return bytes(packet[1:]) if se_mode else bytes(packet)


class Display:
    def __init__(self, path, se_mode, dry_run=False):
        self.path = path
        self.se_mode = se_mode
        self.dry_run = dry_run
        self.fd = None if dry_run else os.open(path, os.O_WRONLY)

    def send(self, packet):
        payload = encode(packet, self.se_mode)
        if self.dry_run:
            print(" ".join("{:3d}".format(b) for b in payload[:8]), flush=True)
        else:
            os.write(self.fd, payload)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def _bool(value):
    v = str(value).strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    raise ValueError("expected true/false, got {!r}".format(value))


def _se(value):
    v = str(value).strip().lower()
    return None if v == "auto" else _bool(v)


def _mode(value):
    v = str(value).strip().lower()
    if v not in ("temp", "usage", "auto"):
        raise ValueError("mode must be temp, usage or auto")
    return v


CONFIG_KEYS = {
    "mode": ("mode", _mode),
    "update_ms": ("update", int),
    "fahrenheit": ("fahrenheit", _bool),
    "alarm": ("alarm", _bool),
    "alarm_temp": ("alarm_temp", int),
    "se": ("se", _se),
    "sensor": ("sensor", str),
}


def load_config(path):
    """Parses 'key = value' lines. Returns a dict of argparse defaults."""
    result = {}
    text = _read(path)
    if text is None:
        return result
    for number, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if "=" not in line:
            log("{}:{}: ignored line without '='".format(path, number))
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        value = value.strip("\"'")
        if key not in CONFIG_KEYS:
            log("{}:{}: unknown option {!r}".format(path, number, key))
            continue
        dest, convert = CONFIG_KEYS[key]
        try:
            result[dest] = convert(value)
        except ValueError as e:
            log("{}:{}: {}: {}".format(path, number, key, e))
    return result


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def _sleep(seconds):
    end = time.monotonic() + seconds
    while _running and time.monotonic() < end:
        time.sleep(min(0.2, max(0.0, end - time.monotonic())))


def run(args):
    if args.sensor:
        temp_path, temp_name = args.sensor, args.sensor
    else:
        temp_path, temp_name = find_temp_sensor()
    if temp_path:
        log("Temperature sensor: {} ({})".format(temp_name, temp_path))
    else:
        log("WARNING: no CPU temperature sensor found (k10temp/zenpower/coretemp). "
            "Temperature will read 0.")

    temp_mode = MODE_TEMP_F if args.fahrenheit else MODE_TEMP_C
    limit = args.alarm_temp
    if limit is None:
        limit = DEFAULT_ALARM_F if args.fahrenheit else DEFAULT_ALARM_C
    interval = args.update / 1000.0
    waiting_logged = False

    while _running:
        if args.dry_run:
            path, product = "(dry-run)", "AK500S"
        else:
            path, product, _pid = find_device()
            if not path:
                if not waiting_logged:
                    log("Display not found (USB 3633:000x). Waiting for it…")
                    waiting_logged = True
                _sleep(5)
                continue
        waiting_logged = False

        se_mode = args.se if args.se is not None else is_se_variant(product)
        try:
            display = Display(path, se_mode, args.dry_run)
        except PermissionError:
            log("Permission denied on {}. Run as root or install the udev rule.".format(path))
            return 1
        except OSError as e:
            log("Cannot open {}: {}".format(path, e))
            _sleep(5)
            continue
        log("Connected: {!r} on {} (SE mode: {})".format(product, path, "yes" if se_mode else "no"))

        try:
            display.send(build_packet(MODE_INIT))
            screen = MODE_USAGE if args.mode == "usage" else temp_mode
            switched_at = time.monotonic()
            before = cpu_times()
            while _running:
                _sleep(interval)
                after = cpu_times()
                usage = usage_between(before, after)
                before = after
                temp = read_temp(temp_path, args.fahrenheit)

                if args.mode == "auto" and time.monotonic() - switched_at >= AUTO_INTERVAL:
                    screen = temp_mode if screen == MODE_USAGE else MODE_USAGE
                    switched_at = time.monotonic()

                value = usage if screen == MODE_USAGE else temp
                display.send(build_packet(screen, value, usage, args.alarm and temp >= limit))
        except OSError as e:
            log("Communication error ({}); reconnecting…".format(e))
            _sleep(2)
        finally:
            display.close()
    log("Stopped.")
    return 0


def self_test(args):
    """Counts 111..999 while filling the bar, then shows 95 °C with the alarm on."""
    path, product, _pid = find_device()
    if not path:
        log("Display not found (USB 3633:000x).")
        return 1
    se_mode = args.se if args.se is not None else is_se_variant(product)
    display = Display(path, se_mode)
    log("Testing {!r} on {}…".format(product, path))
    display.send(build_packet(MODE_INIT))
    time.sleep(1.5)
    for i in range(1, 10):
        display.send(build_packet(MODE_USAGE, i * 111, i * 10 + 10))
        time.sleep(0.4)
    display.send(build_packet(MODE_TEMP_C, 95, 100, True))
    display.close()
    log("Done: the display should now show 95 °C with the alarm on.")
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="deepcool-ak500s",
        description="Linux driver for the DeepCool AK500S DIGITAL status display.",
        epilog="Options given on the command line override the config file. "
               "Docs and issues: https://github.com/orafaeldantas/deepcool-ak500s-linux")
    p.add_argument("-c", "--config", default=DEFAULT_CONFIG,
                   help="config file (default: %(default)s)")
    p.add_argument("-m", "--mode", type=_mode, default="temp",
                   help="temp, usage or auto (auto switches every 5 s; default: temp)")
    p.add_argument("-u", "--update", type=int, default=1000,
                   help="refresh interval in ms (default: 1000)")
    p.add_argument("-f", "--fahrenheit", action="store_true", default=False,
                   help="show temperature in °F")
    p.add_argument("-a", "--alarm", action="store_true", default=False,
                   help="enable the high-temperature alarm")
    p.add_argument("--alarm-temp", type=int, default=None,
                   help="alarm threshold (default: 90 °C / 194 °F)")
    p.add_argument("--sensor", default=None,
                   help="temperature file to use instead of auto-detection "
                        "(e.g. /sys/class/hwmon/hwmon3/temp1_input)")
    se = p.add_mutually_exclusive_group()
    se.add_argument("--se", dest="se", action="store_const", const=True, default=None,
                    help="force DIGITAL SE protocol (no report ID)")
    se.add_argument("--no-se", dest="se", action="store_const", const=False,
                    help="force regular DIGITAL protocol")
    p.add_argument("--list", action="store_true", help="show whether the display is detected and exit")
    p.add_argument("--test", action="store_true", help="run a visual self-test and exit")
    p.add_argument("--dry-run", action="store_true",
                   help="don't open the device; print the first 8 bytes of each packet")
    p.add_argument("-V", "--version", action="version", version="%(prog)s " + __version__)
    return p


def parse_args(argv=None):
    parser = build_parser()
    pre, _ = parser.parse_known_args(argv)
    parser.set_defaults(**load_config(pre.config))
    args = parser.parse_args(argv)
    if args.update < 100:
        parser.error("update interval must be at least 100 ms")
    return args


def main(argv=None):
    if sys.version_info < (3, 6):
        sys.exit("deepcool-ak500s needs Python 3.6 or newer")
    args = parse_args(argv)

    def stop(*_):
        global _running
        _running = False
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    if args.list:
        path, product, pid = find_device()
        if not path:
            print("No supported DeepCool display found.")
            return 1
        print("{} ({}) on {} — SE mode: {}".format(
            product, SUPPORTED_MODELS[pid], path, "yes" if is_se_variant(product) else "no"))
        return 0
    if args.test:
        return self_test(args)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
