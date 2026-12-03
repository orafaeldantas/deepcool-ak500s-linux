# deepcool-ak500s-linux

[![CI](https://github.com/orafaeldantas/deepcool-ak500s-linux/actions/workflows/ci.yml/badge.svg)](https://github.com/orafaeldantas/deepcool-ak500s-linux/actions/workflows/ci.yml)
![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)
![Python 3.6+](https://img.shields.io/badge/python-3.6%2B-blue)

**English** · [Português (Brasil)](README.pt-BR.md)

A Linux driver for the status display of the **DeepCool AK500S DIGITAL** CPU cooler.
It shows CPU temperature and load on the cooler's screen, with the load bar and the
high-temperature alarm, the same way DeepCool's Windows app does. It starts on its own
every time the PC boots.

<!-- Add a photo of your cooler running: docs/images/display.jpg -->
<!-- ![AK500S DIGITAL showing the CPU temperature on Linux](docs/images/display.jpg) -->

- **One file, no dependencies.** Only the Python 3 standard library, which every desktop distro ships.
  No `pip`, no compiling, no kernel module.
- **Works on any distro.** The installer detects systemd, OpenRC or runit and sets up autostart.
- **Robust.** Waits for the display at boot and reconnects after suspend or if the USB cable is unplugged.
- **Safe.** Runs as a sandboxed system service; a udev rule lets you run it without `sudo` too.

---

## Contents

- [Supported hardware](#supported-hardware)
- [Supported distributions](#supported-distributions)
- [Requirements](#requirements)
- [Installation](#installation)
- [Starting automatically at boot](#starting-automatically-at-boot)
- [Configuration](#configuration)
- [Command-line usage](#command-line-usage)
- [Updating](#updating)
- [Uninstalling](#uninstalling)
- [Troubleshooting](#troubleshooting)
- [How it works](#how-it-works)
- [Manual installation](#manual-installation)
- [Development](#development)
- [Credits and license](#credits-and-license)

---

## Supported hardware

| Model | USB ID | Status |
|---|---|---|
| AK500S DIGITAL | `3633:0004` | ✅ Tested |
| AK500S DIGITAL SE | `3633:0004` | 🟡 Same protocol, not tested yet |
| AK400 DIGITAL / SE | `3633:0001` | 🟡 Same protocol, not tested yet |
| AK620 DIGITAL / SE | `3633:0002` | 🟡 Same protocol, not tested yet |
| AK500 DIGITAL | `3633:0003` | 🟡 Same protocol, not tested yet |

If you own one of the 🟡 models, please [open an issue](https://github.com/orafaeldantas/deepcool-ak500s-linux/issues) saying whether it works.

The **PRO**, **G2 NYX**, LS, LQ, AG and CH series use different protocols and are not supported.
For those, see [deepcool-digital-linux](https://github.com/Nortank12/deepcool-digital-linux).

## Supported distributions

The installer only needs a POSIX shell, Python 3.6+ and one of the init systems below.

| Distribution | Init | Notes |
|---|---|---|
| Fedora Workstation / KDE | systemd | ✅ Tested on real hardware |
| Fedora Atomic (Silverblue, Kinoite, Bazzite) | systemd | `/usr/local` and `/etc` are writable, the installer works as is |
| Ubuntu, Debian, Linux Mint, Pop!_OS, Zorin | systemd | |
| Arch, Manjaro, EndeavourOS, CachyOS | systemd | Install Python first on minimal Arch: `sudo pacman -S python` |
| openSUSE Tumbleweed / Leap | systemd | |
| Gentoo | OpenRC or systemd | |
| Alpine | OpenRC | `sudo apk add python3` |
| Artix | OpenRC or runit | |
| Void | runit | `sudo xbps-install python3` |
| NixOS | systemd | Use the [NixOS module](#nixos) instead of the installer |

Only Fedora has been tested with the cooler itself. The other entries are covered by CI
(staged installs for each init system), so they should work; reports are welcome.

## Requirements

1. **The display's USB cable on an internal USB 2.0 header** of the motherboard.
   The display has its own cable, separate from the fan (PWM) and the ARGB cables.
2. **Python 3.6 or newer.** Check with `python3 --version`.
3. **A CPU temperature sensor driver.** It is loaded automatically on almost every distro:
   `k10temp` for AMD, `coretemp` for Intel. Check with `ls /sys/class/hwmon/*/name | xargs cat`.

## Installation

```bash
git clone https://github.com/orafaeldantas/deepcool-ak500s-linux.git
cd deepcool-ak500s-linux
sudo sh install.sh
```

No `git`? Download the ZIP from the green **Code** button on GitHub, extract it, open a
terminal in the folder and run `sudo sh install.sh`.

That's it: the display lights up within a second or two and will come back on every boot.

### What the installer does

1. Detects your init system (systemd, OpenRC or runit).
2. Checks that Python 3.6+ is available.
3. Copies the driver and the files below.
4. Reloads udev so the display gets the new permissions right away.
5. On SELinux systems (Fedora, RHEL), restores the file labels so the service is allowed to run.
6. Enables the service at boot and starts it.
7. Runs `deepcool-ak500s --list` to confirm the display was found.

| File | Purpose |
|---|---|
| `/usr/local/bin/deepcool-ak500s` | The driver |
| `/etc/deepcool-ak500s.conf` | Your settings (never overwritten on reinstall) |
| `/etc/udev/rules.d/99-deepcool-ak500s.rules` | Lets your user access the display without `sudo` and creates `/dev/deepcool-ak500s` |
| `/etc/systemd/system/deepcool-ak500s.service` | Service (systemd) |
| `/etc/init.d/deepcool-ak500s` | Service (OpenRC) |
| `/etc/sv/deepcool-ak500s/run` or `/etc/runit/sv/deepcool-ak500s/run` | Service (runit: Void, Artix) |

### Installer options

```text
sudo sh install.sh                  install, enable at boot and start now
sudo sh install.sh --uninstall      remove everything (keeps the config file)
sudo sh install.sh --init openrc    force an init system: systemd | openrc | runit | none
sudo sh install.sh --no-start       install and enable at boot, but don't start now
sudo PREFIX=/usr sh install.sh      put the program in /usr/bin instead of /usr/local/bin
DESTDIR=/tmp/pkg sh install.sh      stage the files into another root (for packagers)
```

## Starting automatically at boot

The installer already enables the service, so there is nothing else to do. These commands
let you check it or switch it on and off yourself.

**systemd** (Fedora, Ubuntu, Debian, Mint, Arch, openSUSE…)

```bash
systemctl is-enabled deepcool-ak500s       # "enabled" = starts at boot
systemctl status deepcool-ak500s           # is it running now?
sudo systemctl disable --now deepcool-ak500s   # turn off (and stop autostart)
sudo systemctl enable --now deepcool-ak500s    # turn back on
journalctl -u deepcool-ak500s -b           # logs since boot
```

**OpenRC** (Gentoo, Alpine, Artix-OpenRC)

```bash
rc-update show default | grep deepcool     # listed = starts at boot
sudo rc-service deepcool-ak500s status
sudo rc-update del deepcool-ak500s default # stop autostart
sudo rc-update add deepcool-ak500s default # autostart again
cat /var/log/deepcool-ak500s.log
```

**runit** (Void, Artix-runit)

```bash
sudo sv status deepcool-ak500s
sudo rm /var/service/deepcool-ak500s                          # Void: stop autostart
sudo ln -s /etc/sv/deepcool-ak500s /var/service/              # Void: autostart again
# Artix uses /etc/runit/sv and /run/runit/service instead
```

If the display is not plugged in yet when the service starts, the driver simply waits for it,
so the boot order does not matter.

## Configuration

Edit `/etc/deepcool-ak500s.conf` and restart the service.

```bash
sudo nano /etc/deepcool-ak500s.conf
sudo systemctl restart deepcool-ak500s      # or: rc-service … restart / sv restart …
```

```ini
mode = auto          # temp, usage or auto (switches every 5 s)
update_ms = 1000     # refresh interval, minimum 100
fahrenheit = false   # °F instead of °C
alarm = true         # turn on the alarm when the CPU gets hot
alarm_temp = 90      # alarm threshold (°C, or °F if fahrenheit = true)
se = auto            # auto | true | false — DIGITAL SE protocol
# sensor = /sys/class/hwmon/hwmon2/temp1_input   # force a temperature source
```

| Option | Values | Default | What it does |
|---|---|---|---|
| `mode` | `temp`, `usage`, `auto` | `auto` | What the numbers show. `auto` alternates every 5 seconds |
| `update_ms` | ≥ 100 | `1000` | How often the display refreshes, in milliseconds |
| `fahrenheit` | `true` / `false` | `false` | Temperature unit |
| `alarm` | `true` / `false` | `true` | Turns on the display's alarm above `alarm_temp` |
| `alarm_temp` | number | `90` (°C) / `194` (°F) | Alarm threshold |
| `se` | `auto`, `true`, `false` | `auto` | Detects the DIGITAL SE variant from its USB name. Force it only if the screen stays blank |
| `sensor` | path | auto | A `*_input` file in millidegrees, if auto-detection picks the wrong sensor |

The status bar always follows CPU load, in every mode.

## Command-line usage

The program also runs by hand. Stop the service first so the two don't fight over the display.

```text
deepcool-ak500s [options]

  -c, --config FILE   config file (default: /etc/deepcool-ak500s.conf)
  -m, --mode MODE     temp, usage or auto
  -u, --update MS     refresh interval in milliseconds
  -f, --fahrenheit    show °F
  -a, --alarm         enable the alarm
  --alarm-temp N      alarm threshold
  --sensor FILE       temperature file to use
  --se / --no-se      force the DIGITAL SE / regular protocol
  --list              show whether the display is detected
  --test              visual self-test: counts up, fills the bar, ends at 95 °C with the alarm
  --dry-run           don't touch the device, print the packets instead
  -V, --version
```

Command-line options override the config file. Examples:

```bash
deepcool-ak500s --list                          # is the display there?
sudo systemctl stop deepcool-ak500s
deepcool-ak500s --test                          # works without sudo thanks to the udev rule
deepcool-ak500s -m usage -u 500                 # CPU load, twice per second
sudo systemctl start deepcool-ak500s
```

## Updating

```bash
cd deepcool-ak500s-linux
git pull
sudo sh install.sh
```

Your `/etc/deepcool-ak500s.conf` is kept.

## Uninstalling

```bash
sudo sh install.sh --uninstall
sudo rm /etc/deepcool-ak500s.conf    # optional: also delete your settings
```

After uninstalling, the display stops being updated.

## Troubleshooting

**`No supported DeepCool display found`**
- Run `lsusb | grep 3633`. If nothing shows up, the system doesn't see the display: check that its
  cable is on an internal USB 2.0 header and that the header is enabled in the BIOS.

**The display shows nothing / doesn't change**
- Look at the logs (`journalctl -u deepcool-ak500s -b`).
- Run the self-test: `sudo systemctl stop deepcool-ak500s && deepcool-ak500s --test`.
- If the test doesn't change the screen, try `deepcool-ak500s --test --se`, then `--no-se`.
  If one of them works, put `se = true` or `se = false` in the config file.

**Temperature is always 0**
- The CPU sensor driver isn't loaded. Load it with `sudo modprobe k10temp` (AMD) or
  `sudo modprobe coretemp` (Intel).
- To load it at every boot: `echo k10temp | sudo tee /etc/modules-load.d/k10temp.conf` (systemd)
  or add it to `/etc/modules` (Alpine, Debian without systemd).

**Temperature looks too high on an older Ryzen**
- Some Ryzen CPUs (1st-gen and Threadripper) add an offset to `Tctl`. The driver prefers `Tdie`
  when the kernel offers it. You can also pick a sensor yourself with `sensor =` (the `sensors`
  command from `lm_sensors` shows them all).

**`Permission denied on /dev/hidrawN`** when running by hand
- The udev rule only grants access to the user logged in at the local screen. Over SSH, or if
  udev is missing (e.g. Alpine with `mdev`), use `sudo`. The service always runs as root.

**The service fails to start on Fedora/RHEL (SELinux)**
- Run `sudo restorecon -Fv /usr/local/bin/deepcool-ak500s` and restart. This happens if the file
  was copied with `cp` from your home folder instead of using the installer.

**The numbers stop changing**
- The service has probably stopped. Check `systemctl status deepcool-ak500s` and the logs.

## How it works

```
 /sys/class/hwmon (k10temp, coretemp…) ──► temperature ─┐
 /proc/stat ────────────────────────────► CPU load ─────┤
                                                        ▼
                                           deepcool-ak500s (Python)
                                                        │ 64-byte HID report, every second
                                                        ▼
 /sys/class/hidraw  ── finds 3633:0004 ──►   /dev/hidrawN  ──► USB ──► cooler display
```

1. **Finding the display.** It scans `/sys/class/hidraw/*/device/uevent` for the DeepCool vendor
   ID `3633` and a supported product ID, and reads the USB product name to detect SE units.
2. **Reading the CPU.** The temperature comes from the hwmon driver for your CPU (`Tdie`, `Tctl` or
   `Package id 0`); the load comes from the difference between two `/proc/stat` samples.
3. **Talking to the display.** The display is a standard USB HID device, so the kernel already
   exposes it as `/dev/hidrawN`. The driver writes one 64-byte report per second with the mode,
   the three digits, the bar level and the alarm flag. That's why no kernel module is needed.
4. **Recovering.** If a write fails (cable unplugged, suspend), it closes the device and searches
   for it again.

The byte-by-byte format is in [docs/protocol.md](docs/protocol.md).

## Manual installation

If you'd rather not run the installer:

```bash
sudo install -m 755 deepcool_ak500s.py /usr/local/bin/deepcool-ak500s
sudo install -m 644 config/deepcool-ak500s.conf /etc/deepcool-ak500s.conf
sudo install -m 644 udev/99-deepcool-ak500s.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw
```

Then the service for your init system (replace `@BINDIR@` with `/usr/local/bin`):

```bash
# systemd
sed 's|@BINDIR@|/usr/local/bin|' init/systemd/deepcool-ak500s.service | sudo tee /etc/systemd/system/deepcool-ak500s.service
sudo systemctl daemon-reload && sudo systemctl enable --now deepcool-ak500s

# OpenRC
sed 's|@BINDIR@|/usr/local/bin|' init/openrc/deepcool-ak500s | sudo tee /etc/init.d/deepcool-ak500s
sudo chmod +x /etc/init.d/deepcool-ak500s && sudo rc-update add deepcool-ak500s default && sudo rc-service deepcool-ak500s start

# runit (Void)
sudo mkdir -p /etc/sv/deepcool-ak500s
sed 's|@BINDIR@|/usr/local/bin|' init/runit/run | sudo tee /etc/sv/deepcool-ak500s/run
sudo chmod +x /etc/sv/deepcool-ak500s/run && sudo ln -s /etc/sv/deepcool-ak500s /var/service/
```

### NixOS

Copy `deepcool_ak500s.py` next to your `configuration.nix` and add:

```nix
{ pkgs, ... }:
{
  services.udev.extraRules = ''
    SUBSYSTEM=="hidraw", ATTRS{idVendor}=="3633", ATTRS{idProduct}=="000[1-4]", MODE="0660", TAG+="uaccess"
  '';

  environment.etc."deepcool-ak500s.conf".text = ''
    mode = auto
    alarm = true
  '';

  systemd.services.deepcool-ak500s = {
    description = "DeepCool AK500S DIGITAL status display";
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      ExecStart = "${pkgs.python3}/bin/python3 ${./deepcool_ak500s.py} --config /etc/deepcool-ak500s.conf";
      Restart = "on-failure";
    };
  };
}
```

Then `sudo nixos-rebuild switch`. (Not tested on NixOS yet.)

## Development

```text
deepcool_ak500s.py          the driver (single file)
config/                     default settings
udev/                       udev rule
init/systemd|openrc|runit/  service files (@BINDIR@ is filled in by the installer)
install.sh                  POSIX sh installer
tests/                      unit tests, no hardware needed
docs/protocol.md            USB protocol
```

```bash
python3 -m unittest discover -s tests -v                       # tests (fake sysfs, no device)
python3 deepcool_ak500s.py --config /dev/null --dry-run -m auto # print packets instead of sending
DESTDIR=/tmp/stage sh install.sh --init openrc                  # try the installer without touching the system
```

CI runs the tests on several Python versions, ShellCheck on the scripts and a staged install for
each init system on every push.

Contributions are welcome, especially test reports for the 🟡 models.

## Credits and license

- Written by **Rafael Dantas** ([@orafaeldantas](https://github.com/orafaeldantas)).
- USB protocol mapped by the [deepcool-digital-linux](https://github.com/Nortank12/deepcool-digital-linux)
  project (Nortank12 and contributors).
- This project is licensed under the [GNU GPL v3.0 or later](LICENSE).
- Not affiliated with or endorsed by DeepCool. "DeepCool" and "AK500S DIGITAL" are trademarks of
  their owner.
