# Changelog

## 1.0.0 — 2026-12-03

First public release.

- Temperature (°C/°F), CPU usage and auto modes, status bar and high-temperature alarm
- Automatic detection of the display and of the DIGITAL SE variant
- Reconnects after suspend/resume or if the USB cable is unplugged
- Config file at `/etc/deepcool-ak500s.conf`
- Installer for systemd, OpenRC and runit, with a udev rule for rootless use
- Unit tests and CI that run without the hardware
