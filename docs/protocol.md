# AK DIGITAL display protocol

The display is a plain USB HID device (`3633:0004` for the AK500S). Linux binds it to the
generic `hid-generic` driver and exposes it as `/dev/hidrawN`, so no kernel module is
needed: the host only has to write HID output reports.

## Packet

Every message is a 64-byte output report. Unused bytes are `0`.

| Byte | Value | Meaning |
|---|---|---|
| D0 | `16` | Report ID |
| D1 | `170` | Status-bar animation (sent once, as the init sequence) |
|    | `19` | Temperature mode, °C |
|    | `35` | Temperature mode, °F |
|    | `76` | CPU usage mode, % |
| D2 | `1`–`10` | Status bar segments |
| D3 | `0`–`9` | Hundreds digit |
| D4 | `0`–`9` | Tens digit |
| D5 | `0`–`9` | Units digit |
| D6 | `1` | High-temperature alarm on |
| D7–D63 | `0` | Not used |

### DIGITAL SE variant

SE units use the same packet **without the report ID**: every byte moves one position to the
left and 63 bytes are written. They identify themselves with a product string that does not
start with `AK` (the AK400 DIGITAL SE, for example, reports `A400`), which is how the driver tells
them apart.

## Session

1. Open `/dev/hidrawN` for writing.
2. Send the init packet (`D1 = 170`): the bar plays its start-up animation.
3. Send a status packet every second or so.

## Examples

```
57 °C, 42 % load        16 19  4 0 5 7 0 …
135 °F, 80 % load       16 35  8 1 3 5 0 …
100 % load, alarm on    16 76 10 1 0 0 1 …
same 57 °C on an SE        19  4 0 5 7 0 …
```

## Status bar

The driver drives the bar from CPU load in every mode: 1 segment below 15 %,
otherwise load ÷ 10 rounded to the nearest segment (up to 10).

## Models with the same protocol

| PID | Model |
|---|---|
| `0x0001` | AK400 DIGITAL / DIGITAL SE |
| `0x0002` | AK620 DIGITAL / DIGITAL SE |
| `0x0003` | AK500 DIGITAL |
| `0x0004` | AK500S DIGITAL / DIGITAL SE |

## Credits

Mapping table from the [deepcool-digital-linux](https://github.com/Nortank12/deepcool-digital-linux)
project by Nortank12 (GPL-3.0).
