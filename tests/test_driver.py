# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Rafael Dantas
"""Unit tests that run without the hardware: python3 -m unittest discover tests"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import deepcool_ak500s as d  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


class PacketTests(unittest.TestCase):
    def test_init_packet(self):
        p = d.build_packet(d.MODE_INIT)
        self.assertEqual(len(p), 64)
        self.assertEqual(list(p[:3]), [16, 170, 0])
        self.assertEqual(sum(p[2:]), 0)

    def test_temperature_celsius(self):
        p = d.build_packet(d.MODE_TEMP_C, 57, 42, False)
        self.assertEqual(list(p[:7]), [16, 19, 4, 0, 5, 7, 0])

    def test_temperature_fahrenheit_three_digits(self):
        p = d.build_packet(d.MODE_TEMP_F, 135, 80, False)
        self.assertEqual(list(p[:7]), [16, 35, 8, 1, 3, 5, 0])

    def test_usage_and_alarm(self):
        p = d.build_packet(d.MODE_USAGE, 100, 100, True)
        self.assertEqual(list(p[:7]), [16, 76, 10, 1, 0, 0, 1])

    def test_values_are_clamped(self):
        self.assertEqual(d.digits(1500), (9, 9, 9))
        self.assertEqual(d.digits(-4), (0, 0, 0))

    def test_status_bar(self):
        self.assertEqual(d.status_bar(0), 1)
        self.assertEqual(d.status_bar(14), 1)
        self.assertEqual(d.status_bar(15), 2)
        self.assertEqual(d.status_bar(44), 4)
        self.assertEqual(d.status_bar(45), 5)
        self.assertEqual(d.status_bar(100), 10)

    def test_se_encoding_drops_report_id(self):
        p = d.build_packet(d.MODE_TEMP_C, 57, 42)
        self.assertEqual(len(d.encode(p, False)), 64)
        se = d.encode(p, True)
        self.assertEqual(len(se), 63)
        self.assertEqual(list(se[:6]), [19, 4, 0, 5, 7, 0])

    def test_se_detection(self):
        self.assertFalse(d.is_se_variant("AK500S"))
        self.assertTrue(d.is_se_variant("A500S"))
        self.assertTrue(d.is_se_variant(None))


class UsageTests(unittest.TestCase):
    def test_usage(self):
        self.assertEqual(d.usage_between((1000, 800), (1100, 850)), 50)
        self.assertEqual(d.usage_between((1000, 800), (1000, 800)), 0)

    def test_proc_stat(self):
        with tempfile.TemporaryDirectory() as tmp:
            stat = os.path.join(tmp, "stat")
            write(stat, "cpu  100 0 50 800 50 0 0 0 0 0\ncpu0 1 2 3 4\n")
            self.assertEqual(d.cpu_times(stat), (1000, 850))


class SysfsTests(unittest.TestCase):
    def test_find_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            usb = os.path.join(tmp, "usb1", "1-4")
            hid = os.path.join(usb, "1-4:1.0", "0003:3633:0004.0001")
            write(os.path.join(usb, "product"), "AK500S\n")
            write(os.path.join(hid, "uevent"),
                  "HID_ID=0003:00003633:00000004\nHID_NAME=DeepCool AK500S\n")
            classdir = os.path.join(tmp, "class")
            os.makedirs(os.path.join(classdir, "hidraw3"))
            os.symlink(hid, os.path.join(classdir, "hidraw3", "device"))
            # an unrelated device first
            other = os.path.join(tmp, "other")
            write(os.path.join(other, "uevent"), "HID_ID=0003:0000046D:0000C52B\n")
            os.makedirs(os.path.join(classdir, "hidraw0"))
            os.symlink(other, os.path.join(classdir, "hidraw0", "device"))

            self.assertEqual(d.find_device(classdir), ("/dev/hidraw3", "AK500S", 4))

    def test_no_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(d.find_device(tmp), (None, None, None))

    def test_temp_sensor_prefers_tdie(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(os.path.join(tmp, "hwmon0", "name"), "nvme\n")
            write(os.path.join(tmp, "hwmon0", "temp1_input"), "40000\n")
            hw = os.path.join(tmp, "hwmon1")
            write(os.path.join(hw, "name"), "k10temp\n")
            write(os.path.join(hw, "temp1_label"), "Tctl\n")
            write(os.path.join(hw, "temp1_input"), "72000\n")
            write(os.path.join(hw, "temp2_label"), "Tdie\n")
            write(os.path.join(hw, "temp2_input"), "62125\n")
            path, name = d.find_temp_sensor(tmp)
            self.assertEqual(name, "k10temp/Tdie")
            self.assertEqual(d.read_temp(path, False), 62)
            self.assertEqual(d.read_temp(path, True), 144)

    def test_coretemp_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            hw = os.path.join(tmp, "hwmon4")
            write(os.path.join(hw, "name"), "coretemp\n")
            write(os.path.join(hw, "temp1_label"), "Package id 0\n")
            write(os.path.join(hw, "temp1_input"), "48000\n")
            write(os.path.join(hw, "temp2_label"), "Core 0\n")
            write(os.path.join(hw, "temp2_input"), "45000\n")
            self.assertEqual(d.find_temp_sensor(tmp)[1], "coretemp/Package id 0")


class ConfigTests(unittest.TestCase):
    def test_config_and_cli_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = os.path.join(tmp, "c.conf")
            write(conf, "# comment\nmode = auto\nupdate_ms = 500  # inline\n"
                        "alarm = yes\nalarm_temp = 80\nse = auto\nfahrenheit = false\n")
            args = d.parse_args(["--config", conf])
            self.assertEqual((args.mode, args.update, args.alarm, args.alarm_temp, args.se),
                             ("auto", 500, True, 80, None))
            args = d.parse_args(["--config", conf, "-m", "usage", "--se"])
            self.assertEqual((args.mode, args.se), ("usage", True))

    def test_missing_config_uses_defaults(self):
        args = d.parse_args(["--config", "/nonexistent/file.conf"])
        self.assertEqual((args.mode, args.update, args.alarm), ("temp", 1000, False))

    def test_bad_values_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = os.path.join(tmp, "c.conf")
            write(conf, "mode = rainbow\nupdate_ms = fast\nfoo = bar\n")
            self.assertEqual(d.load_config(conf), {})

    def test_shipped_config_is_valid(self):
        conf = os.path.join(os.path.dirname(__file__), "..", "config", "deepcool-ak500s.conf")
        cfg = d.load_config(conf)
        self.assertEqual(cfg["mode"], "auto")
        self.assertTrue(cfg["alarm"])


if __name__ == "__main__":
    unittest.main()
