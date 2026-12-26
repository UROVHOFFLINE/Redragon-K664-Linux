# K664 USB observations

## Verified on the connected keyboard

The device reported BY Tech Gaming Keyboard, USB 258a:010c, bcdDevice 1006. Vendor interface 1 has a 227-byte descriptor. Wired report 6 carries 519 payload bytes plus the ID. The application rechecks the opened character device with HIDIOCGRAWINFO and HIDIOCGRDESC before sending a query. Linux hidraw numbering can change on reconnect.

All five supported reads use a 520-byte HIDIOCSFEATURE request, right padded with zeroes, followed after 30 ms by HIDIOCGFEATURE for report 6. SET_FEATURE here sends the question. Each command requests data without programming settings. No arbitrary command interface exists. The page and reply length are checked alongside the report ID and command. One process at a time can hold the application's advisory lock.

| Purpose | Request header, hexadecimal | Observed reply |
|---|---|---|
| Model | 06 82 01 00 01 00 06 00 | Same header plus 03 00 00 00 00 9c |
| Base assignments (opt-in) | 06 83 00 00 01 00 00 02 | Same header plus 512 bytes. Only the Fn record is reported. |
| Settings | 06 84 00 00 01 00 80 00 | Same header plus 128 bytes ending in 5a a5 |
| Palette candidate | 06 8a 00 00 01 00 00 02 | 520 bytes total, including the header. Model bytes at payload offsets 483–488. |
| Custom lighting candidate | 06 86 00 00 01 00 80 01 | 392 bytes total, including the header. The 384 payload bytes have no confirmed end marker. |

The model payload matches the Psd field of the supplied installer. This distinguishes the observed board from other models using the same USB IDs. This comparison cannot authenticate the hardware. The settings marker checks the response format only. The application refuses to read settings on a model mismatch. Never use shared USB IDs alone to authorize configuration changes.

The receiver observed at 3554:fa09, revision 0102, has a different descriptor with 19-byte input/output payloads on report 0x13 and a 7-byte feature payload on report 6. It is detected passively. No wireless model exchange has been validated.

## Evidence and limits

- Static inspection of Redragon_K664-Software.exe, SHA-256 077a79be1b5182f86af21bef482bd84805b7ce3e263d13060420d272f5e76513. KB.ini supplied identifiers, options and 94 layout entries. OemDrv.exe contains packet construction for 0x82 and 0x84. The Windows software was never executed or bundled.
- Both USB descriptor pairs are preserved in k664/profile.json. The keyboard drawing uses UI coordinates. Physical LED addresses remain unverified.
- The first Fn + Down test produced no visible dimming and zero changed bytes. The lights appeared continuous. An effect guess from payload byte 10 did not have sufficient evidence. No effect or brightness decoding is claimed.
- The initial read and later measurements returned the same settings checksum. The protocol is not proven for other revisions. A plausible trailing marker cannot rule out every stale or incomplete response.

## Wired lighting measurements

The two additional read commands were identified in the supplied K664 utility and compared with [published notes for a related controller](https://github.com/deets-137/DeetsRGB/blob/main/docs/protocol.md). The lengths and headers above were observed on revision 1006. The standard dashboard and check commands still issue only the model and settings reads.

Two independent captures and a subsequent paired read returned identical 128-, 512- and 384-byte blocks. The new lighting command requires two matching passes under one device lock. Each pass re-verifies the model, checks the settings marker and checks the model bytes in the 512-byte block before reading the last block. The paired comparison detects transient data differences. It cannot detect a device consistently returning stale data.

The first observed 512-byte payload contained 13 repetitions of a 21-byte pattern at offsets 21 through 293 inclusive. Each pattern splits into seven triplets resembling red, green, blue, yellow, magenta, cyan and white in RGB order. The logical effect assignments and wire color order remain unconfirmed. The 384-byte block contained sparse values. Its storage order and relationship to the live LEDs are unverified.

## Initial shortcut observations on revision 1006

In wired mode, Fn + Space and Fn + Right Shift produced no visible lighting response. Each subsequent paired capture matched the baseline across all three blocks. The first comparison used a prior session's baseline, so it cannot exclude a temporary change. The second used the immediately preceding capture. Static data does not tell us whether the keyboard saw either chord.

A separate read-only diagnostic queried the base and secondary key assignments twice each using report 6, command 0x83, selectors 0 and 1 and a 512-byte payload per table. It checked the model before the reads and verified settings again afterward. Only the explicit fn-check command requests the base table. The secondary layer was read separately during diagnosis. No keystrokes or macro contents were captured.

| Physical legend | Layout index | Base record | Secondary record |
| --- | ---: | --- | --- |
| Fn | 59 | 00 80 00 00 | 00 00 00 00 |
| Semicolon | 63 | 00 00 00 33 | 00 00 00 4a |
| Space | 35 | 00 00 00 2c | 07 00 00 0b |
| Right Shift | 82 | 00 20 00 00 | 08 00 00 00 |
| Down | 89 | 00 00 00 51 | 08 03 02 00 |

The secondary mappings for these shortcuts match the bundled K664 configuration. The Fn position has the bit usually associated with Right GUI in a USB modifier mask. Firmware can intercept a physical key before producing a host event. This stored record alone does not prove that Fn sends Right GUI or that the switch is faulty. The base F1, F2, F10, F11 and F12 entries look like the media-first layout in the Gloria Pro manual. Active OS mode has not been confirmed.

### Focused input test

The test window recognized Right Ctrl first. The physical Fn + semicolon combination then produced Right Super + semicolon in X11, matching the stored modifier bit at index 59. The same chord produced the same result through the 2.4 GHz receiver. Both tests used the same laptop with the US pc105 layout.

### Fn repair on one wired keyboard

The K664 installer lists four layers. Two identical reads of the settings and all four tables (selectors 0 through 3) found no Fn record. The supplied KB.ini maps K87 to index 59 with action type 0x02, key 0xfa and no modifiers. In the extracted OemDrv.exe the CDevG5KB encoder at 0x48a640 handles that combination at 0x48a70b–0x48a72c and returns 0x0000000d. The corresponding four bytes in little-endian order are `0d 00 00 00`.

A separate one-time test outside the application used a private backup and checked two fresh reads against it before sending one base table. Only payload offsets 236 and 237 differed. Two more matching reads confirmed the new record at index 59. Every other byte across all four 512-byte tables and the 128-byte settings block matched the backup. With the same host and connection, the focused test then received Home with no visible modifier for Fn + semicolon. This identifies the stored Fn assignment as the cause of that failure on this keyboard. The origin of the previous assignment is unknown.

The diagnostic app recognizes the two observed records and still rejects programming commands. A whole-table write risks losing other assignments. No backup from another keyboard should be used.

### Lighting with Fn working

Fn + Space switched the backlight off. A second press brought back the original appearance. The baseline, two captures while dark and a final capture after restoration all matched across the 128 settings bytes, 512 palette bytes and 384 custom bytes. Each capture used two independent passes. A zero-byte difference cannot tell the user whether the LEDs are on.

The [Gloria Pro guide](https://manuals.plus/redragon/gloria-pro-3-mode-hot-swappable-gasket-keyboard-manual) describes Fn + Down and Fn + Up as brightness controls. The user confirmed that four steps down from full brightness turned the backlight completely dark and four steps up brought it back to full. Repeated Fn + Up produced two indicator flashes, possibly signaling the upper limit.

The user recognized the color changes as consistent with a reactive effect previously configured in Windows. Pressing a key briefly darkens it before it shows the next color. This explains why the colors can shift during a brightness adjustment. We closed this observation as expected behavior. The lighting alone gives no evidence of a switch or key assignment fault.

After the first Fn + Down, only settings offset 74 (0x4a) changed, from 04 to 03. One capture after Fn + Up failed the stability check and was discarded. Several stable captures still showed 03. After the full down/up cycle, offset 74 returned to 04 and all 1,024 bytes matched the baseline. We did not capture every intermediate step or the minimum. Offset 74 is a candidate brightness field for this effect only.

Matching captures establish that the measured data agreed at the times sampled. They cannot establish that each key displayed the same color. The link between the candidate lighting tables and live LED output remains unverified.

## Fn across connection modes

After the wired repair, the user disconnected USB and confirmed the switch was in 2.4G. A passive scan showed the receiver (`3554:fa09`) and no wired K664. The only connected Bluetooth HID device was a mouse. The user confirmed Fn + Space disabled the lighting. After checking Right Ctrl for focus, the same test window used for USB received Home without a visible modifier for Fn + semicolon. On the receiver before the repair, it had received Right Super + semicolon. The corrected assignment survived the mode switch on this keyboard. The receiver was never used to read or write the keymap.

On Bluetooth, Linux reported two names during pairing, BT3.0 Keyboard and BT5.0 Keyboard. The test used only the BT5.0 entry. BlueZ reported it paired and connected, and the wired interface was absent. The user confirmed normal typing and the backlight toggling off and back on with Fn + Space. The focused window received Home without a visible modifier for Fn + semicolon. The USB receiver remained plugged in. The window observes the focused event without identifying its source device.

The BT5.0 entry appeared on Linux HID bus `0005` with IDs `3554:fa07` and a 246-byte report descriptor. Its SHA-256 was `b988557af8618859334898ace5ecf3007fddd9109bada83ce7e067af9b75b47d`. The tool counts matching sysfs entries without using Bluetooth addresses, opening input devices or sending configuration reports. Other firmware revisions and the BT3.0 entry remain untested.

## Bluetooth battery reporting

The dashboard and battery command match one Bluetooth HID descriptor and its HID_UNIQ address to a connected BlueZ Device1 with resolved services and the tested vendor/product IDs. They use the read-only [Battery1 Percentage](https://manpages.debian.org/testing/bluez/org.bluez.Battery.5.en.html). Addresses remain in memory only. A missing or ambiguous match fails the reading. The optional verification command reads the standard Battery Level characteristic (0x2A19) under that same device's [Battery Service](https://www.bluetooth.com/specifications/specs/battery-service/) (0x180F).

On the tested unit, UPower's keyboard entry, BlueZ and a direct read all reported 100%. BlueZ identified the GATT Battery Service as its source. These readings share the same gauge. Repeat the comparison after normal use at lower charge to check whether Linux follows changes. No claims about calibration, discharge rate or battery life follow from this test.

## Next experiment

To test persistence after a complete power cycle, disconnect the USB cable, switch the keyboard off, then reconnect using a previously paired mode. Repeat the Home test in an empty text editor. Type `abcd`, hold Fn and tap semicolon, release both keys, then type lowercase `x`. The expected result is `xabcd`. A switch between active modes alone does not establish persistence after power loss.

## References

- [Gloria Pro operation and shortcut guide](https://manuals.plus/redragon/gloria-pro-3-mode-hot-swappable-gasket-keyboard-manual)
- [Related BY Tech matrix documentation](https://github.com/not-ayan/openaula#memory-map--matrix-encoding) lists the key-record format for a different keyboard.
- [Redragon K664 software](https://redragonshop.com/blogs/product-download/redragon-k664-gaming-keyboard)
- [K664WBP-RGB-PRO shortcut guide, Polish](https://www.mediaexpert.pl/products/files/63/6341424/Instrukcja-obslugi-REDRAGON-Gloria-Pro.pdf)
- [Linux hidraw API](https://docs.kernel.org/hid/hidraw.html)
- [Aula Manager protocol notes](https://github.com/free-soldier28/Aula-Manager/blob/main/docs/PROTOCOL.md) and [Keylux protocol notes](https://github.com/SibteProf/keylux/blob/main/docs/PROTOCOL.md) provided comparative evidence for query framing. Field interpretations vary by board.
