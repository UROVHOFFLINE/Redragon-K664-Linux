# K664 Linux

**1.0.0** · [Release notes](docs/releases/v1.0.0.md) · [GNU GPL v3](LICENSE)

K664 Linux is a native GTK 3 companion for the **Redragon Gloria Pro K664WBP-RGB-PRO**. Correct overlapping Caps Lock presses on X11, check the Bluetooth battery and compare wired keyboard settings. The app works offline without Windows software, a separate daemon or a background key listener.

![Dashboard showing both wired interfaces, login and Caps Lock controls, and the 94-key shortcut explorer](docs/dashboard.png)

*The screenshot uses simulated wired readings. Both optional checkboxes are off on a fresh installation.*

## Quick start on Linux Mint XFCE

Use system Python 3.10 or newer. On Mint, install the dashboard and optional X11 tools if missing.

```sh
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 xinput x11-xkb-utils x11-xserver-utils
```

Download **K664.pyz** and **K664.pyz.sha256** from the same GitHub release. Put them in a folder you plan to keep. Open a terminal in that folder and run as your regular desktop user.

```sh
sha256sum -c K664.pyz.sha256 && /usr/bin/python3 K664.pyz
```

If the checksum fails, stop and download both files again. To run a source checkout instead, use `/usr/bin/python3 -m k664` from its root. To build your own zipapp, run `/usr/bin/python3 -B build.py`.

## Fix fast Caps Lock typing

If you use Caps Lock for capital letters and sometimes type `WHen` instead of `When`, try the optional timing correction.

1. Connect the K664, turn Caps Lock off and select **Fix Caps Lock timing**.
2. Check for **correction active** below the checkbox. For the tested wired model, look for both **Wired** and **Wired secondary**. A missing secondary interface can leave some keypresses uncorrected.
3. Select **Start in tray at login** if you want the app to start hidden in future sessions.

The correction requires X11 and one of two tested US pc105 maps, with or without XFCE's Ctrl+Alt+Backspace option. The app checks device descriptors and layout fingerprints. It skips ambiguous devices and unknown maps. The correction changes the X11 session only. It never writes to keyboard firmware.

While enabled, the app checks the layout on launch, after connection changes and about once a minute. If Caps Lock was on during a check, turn it off and click **Reapply fix** or wait for the next check.

## Tray, upgrades and removal

- **Close** hides the window. Click the keyboard tray icon or launch the app again to reopen it. If the icon is missing in XFCE, add the **Status Tray Plugin** to your panel.
- **Quit** exits the app. It leaves the current session layout and saved preferences in place.
- **Upgrade** by clearing **Start in tray at login** and quitting the old copy before starting the new one. Enable startup again from the permanent location. The Caps Lock preference carries over.
- **Remove** by connecting the keyboard, turning Caps Lock off and clearing **Fix Caps Lock timing**. Confirm **original layout** for each connected interface. Use **Restore layout** to retry if needed. Clear **Start in tray at login**, choose **Quit** and remove the downloaded files. Your own snapshots remain wherever you saved them.

## Connection support

| Connection | VID/PID | What works |
| --- | --- | --- |
| Wired USB | `258a:010c` | Model verification on revision `1006`, settings comparisons, Fn and lighting diagnostics, Caps Lock correction |
| 2.4 GHz receiver | `3554:fa09` | Receiver detection and Caps Lock correction. Presence alone cannot confirm pairing. |
| Bluetooth 5.0 LE | `3554:fa07` | Matched HID detection, BlueZ battery reporting and Caps Lock correction |

Bluetooth Classic is untested. The 94-key drawing is a shortcut guide. This version does not program RGB, rebind keys, record macros or flash firmware. The [Fn repair](PROTOCOL.md#fn-repair-on-one-wired-keyboard) was a separate hardware experiment. This independent project has no affiliation with Redragon.

## Using the dashboard

For wired diagnostics, connect a USB data cable and set the keyboard switch to OFF. For [battery readings](#bluetooth-battery), disconnect the cable and use the paired BT5.0 connection. The dashboard was tested on Linux Mint XFCE x86-64 with Python 3.12.

1. The initial wired check runs once. Confirm **Model verified**. After changing cables, choose **Read keyboard** to check again. The badge represents the last manual or initial reading.
2. Select a key in the drawing or the dropdown. The shortcut guide uses the model manual. Clicking a key never generates a keypress.
3. Save a baseline with **Save snapshot**. Change one setting physically if desired. Wait for the lights to settle, then select **Read keyboard**. Settings comparison lists zero-based payload offsets and hexadecimal values since the previous successful read. A failed read clears the comparison baseline.
4. Save a second snapshot under a different name. The app refuses to overwrite an existing file. Files contain the 128 settings bytes, model metadata, time of export and a checksum. They contain no input events. Treat snapshots as private. They are diagnostic files, not full backups. There is no restore command.

## Terminal

Run from the source directory, or replace `python3 -m k664` with `python3 K664.pyz`.

```sh
python3 -m k664 scan
python3 -m k664 check
python3 -m k664 snapshot before.json
# Optionally change one setting using the physical keyboard.
python3 -m k664 snapshot after.json
python3 -m k664 diff before.json after.json
```

Scan reads sysfs only. It can show the Bluetooth keyboard and USB receiver together. The receiver remains visible when the keyboard is asleep or using another connection. Bluetooth detection requires the tested HID ID and descriptor. A match cannot prove the model or which keyboard produced a keystroke. The app never initiates pairing. Settings queries use only the wired vendor interface. Diff works offline.

If the app shows no access, check the active local user's ACL on the node printed by scan using getfacl. Reconnect the wired device and close other lighting tools. A sandbox can show sysfs without exposing /dev/hidraw nodes. Avoid broad device permission changes or running this app as root.

## Bluetooth battery

With the paired BT5.0 keyboard connected, click **Read keyboard** to refresh the dashboard. The time shown is when the app checked BlueZ. The keyboard may have supplied the percentage earlier. There is no background battery polling or history. If the reading is unavailable after switching modes, wait for BlueZ to reconnect and select **Read keyboard** again. A lower value after reconnect does not by itself measure power consumed.

```sh
/usr/bin/python3 -m k664 battery
/usr/bin/python3 -m k664 battery --verify
```

The first command shows the percentage Linux has for the matching keyboard. The second also asks the keyboard for its standard Battery Level and compares both readings. A match means the values agree at this check. It cannot establish how accurately the keyboard measures its charge. Verification exits with 0 on agreement, 1 on disagreement and 2 if a reading is unavailable. No Bluetooth address is printed or saved.

## Check the physical Fn position

Run `python3 -m k664 fn-check` on a wired keyboard. This optional check requests the stored base assignments twice, verifies the layout against three reference keys and reports only the four bytes for the Fn position. It reads no keystrokes and saves no keymap.

On the tested revision 1006 keyboard, `00 80 00 00` produced Right Super and `0d 00 00 00` activated Fn. Other assignments remain unidentified. To check the behavior, type `abcd` in an empty text editor, hold Fn and tap semicolon, release both, then type lowercase `x`. With Home working, you should see `xabcd`. See [the focused test](PROTOCOL.md#focused-input-test).

## Experimental wired lighting test

The following optional commands capture the settings block plus two candidate lighting tables. Close other lighting tools first. Use one physical shortcut between captures, wait for the visible effect to settle and record what changed. Leave the keyboard connected by cable.

Record brightness separately from any effect triggered by pressing a key. For example, the tested keyboard used a reactive lighting profile that briefly darkens a pressed key before showing the next color. Even a perfect match between captures cannot confirm that the LEDs look the same.

```sh
python3 -m k664 lighting baseline.json
# Make one visible lighting change on the physical keyboard.
python3 -m k664 lighting changed.json
python3 -m k664 lighting-diff baseline.json changed.json
# Restore the original appearance with the keyboard controls.
python3 -m k664 lighting restored.json
python3 -m k664 lighting-diff baseline.json restored.json
```

Each capture checks that two successive reads agree. The comparison prints zero-based offsets within each block. Keep these diagnostic files local. They cannot be used to restore settings. The ordinary snapshot and diff commands use a separate format.

## Development

```sh
python3 -B -m unittest discover -v
python3 -B -m tests.render
python3 -B build.py
```

The unit suite runs offline. The optional second command needs a desktop display, uses simulated device responses, and creates no visible window. The build produces `K664.pyz`. Run it with `/usr/bin/python3 K664.pyz`. For an opt-in live test use `python3 -B -m tests.live_view` with a connected K664. Both GTK tests accept an optional output PNG path for the app's own offscreen rendering.

See [PROTOCOL.md](PROTOCOL.md) for evidence, outstanding questions, and the next experiment.

The GitHub workflow checks pushes to every branch and pull requests to any branch with offline tests, a package build and a simulated GTK session. It does not access live hardware or publish releases.

See [Contributing](CONTRIBUTING.md) for testing and hardware reporting guidelines.

See [FEATURES.md](FEATURES.md) for research progress and future work.
