# Gloria Pro K664 feature tracker

Scope is the 94-key K664WBP-RGB-PRO. Evidence comes from [the extracted KB.ini profile](k664/profile.json), [protocol notes](PROTOCOL.md) and hardware testing. The profile records the installer SHA-256. Match it before comparing versions.

**Observed** means a documented hardware result. **Profile** means model-specific configuration data only. **Resource** means a reported installer label that could be shared across models. **Goal** means a requested capability without sufficient evidence of Windows or device support. **Prior** identifies work reported from the recovered development snapshot. Neither static fields nor UI labels establish an available hardware command.

## Lighting inventory

LedOpt1 through LedOpt18 in order. Values below are raw profile fields. All 18 have light=1 and direct=0. Light and Speed options both list 0–4. DefLedIndex is 10 and LedMask is 0x22000. Their interpretation and the relationship to live settings need testing. No preset names, write commands or physical LED addresses are assigned here.

| Entry | hw | effect | speed | random | color | Device validation |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 0 | 1 | 1 | Pending |
| 2 | 2 | 3 | 1 | 1 | 1 | Pending |
| 3 | 3 | 2 | 1 | 0 | 0 | Pending |
| 4 | 4 | 19 | 1 | 1 | 1 | Pending |
| 5 | 5 | 15 | 1 | 1 | 1 | Pending |
| 6 | 6 | 13 | 1 | 1 | 1 | Pending |
| 7 | 7 | 20 | 1 | 1 | 1 | Pending |
| 8 | 8 | 16 | 1 | 1 | 1 | Pending |
| 9 | 9 | 18 | 1 | 1 | 1 | Pending |
| 10 | 10 | 5 | 1 | 1 | 1 | Pending |
| 11 | 11 | 7 | 1 | 1 | 1 | Pending |
| 12 | 12 | 17 | 1 | 1 | 1 | Pending |
| 13 | 13 | 12 | 1 | 1 | 1 | Pending |
| 14 | 14 | 8 | 1 | 1 | 1 | Pending |
| 15 | 15 | 28 | 1 | 0 | 0 | Pending |
| 16 | 16 | 30 | 1 | 0 | 0 | Pending |
| 17 | 17 | 14 | 1 | 0 | 0 | Pending |
| 18 | 18 | 29 | 1 | 1 | 1 | Pending |

LedOpt19 has hw=21 and six zero fields. LedOpt20 is all zero. Prior research reports custom and off modes. Confirm their association with these rows independently.

| Capability | Evidence and Linux status | Next check |
|---|---|---|
| Preset selection and reactive effects | Profile above. Prior observation of reactive colors on keypress | Match each effect to observed behavior and repeatable settings changes |
| Lighting off | Prior observation of Fn+Space toggle | Compare off/on captures and restoration |
| Brightness | Prior observation of offset 74 changing 04 → 03 → 04 on one effect | Repeat across levels and presets |
| Speed, direction, random color | Profile flags only. No direction flag set among the 18 | Check exposed controls per effect before offering them |
| Color selection and palettes | Prior 512-byte candidate from 0x8A | Identify channel order and palette slots |
| Per-key editing, custom profiles | Prior 384-byte candidate from 0x86 and 94 UI positions | Establish LED order, unused positions and profile boundaries |
| Music modes | Resource only. Prior report of 11 labels, names unavailable | Recover exact names, model gating and host/device responsibility |
| System audio, sensitivity, smoothing | Goal | Prototype local audio analysis with synthetic signals and explicit activation |
| Live preview | Goal. Current board shows key selection and shortcuts | Verify software rendering separately from hardware synchronization |

## Assignments and macros

| Capability | Evidence and Linux status | Next check |
|---|---|---|
| Key rebinding and Fn layers | Profile LayerNum=4. Prior four 512-byte maps, base read 0x83. One authorized repair verified K87 at index 59 across three transports | Decode read-only fixtures, preserve unknown fields. Do not repeat repair |
| Media keys, keyboard shortcuts | Shortcut guide exists. Prior Fn+semicolon Home confirmed | Identify assignment types independently of fixed shortcuts |
| Mouse buttons and disabling keys | Goal | Confirm board-specific assignment records |
| Debounce | Goal | Determine whether adjustable on this revision |
| Restore individual keys and factory defaults | Goal | Identify authoritative defaults and recovery scope before any reset |
| Macro editor and recorder | Goal | Start with offline editing. Restrict recording to deliberate foreground sessions |
| Press/release, editable delays, timing | Goal | Verify event format, timing units and limits |
| Repeat, playback and key assignment | Goal | Establish playback location, cancellation and storage limits |
| Macro import/export and reusable libraries | Goal | Design versioned local files and reject invalid events |

## Devices and profiles

| Capability | Evidence and Linux status | Next check |
|---|---|---|
| Connection status | Observed wired 258a:010c rev 1006 and receiver 3554:fa09 rev 0102. Prior Bluetooth LE 3554:fa07 | Validate hotplug per transport. BT3 Classic ID unknown. Receiver presence alone cannot establish pairing |
| Model and firmware information | Observed wired 0x82 model payload 03 00 00 00 00 9C. Profile Fw=24 | Distinguish live firmware version from USB revision and installer fields |
| Battery | Prior LE BlueZ, UPower and GATT 0x2A19 agreed at 100%. Dashboard showed 82% then 75% across a mode switch | Compare simultaneous lower-level readings, stale reconnect values and receiver support |
| Sleep | Profile SleepTime=180 | Establish units, supported modes and range |
| Backup, comparison and restoration | Observed 128-byte settings read via 0x84. Published snapshots and offline diff. Prior broader captures | Verify completeness, model binding and safe restoration separately |
| Multiple profiles and import/export | Goal | Separate local named configurations from possible onboard slots. Validate file versions |
| Firmware management | Goal, deferred | Requires separate compatibility, integrity, power-loss and recovery validation |
| Linux Caps Lock timing | Bluetooth and wired reconnect passed on RC2 and RC3 respectively. RC4 passed XFCE login with wired and receiver interfaces | See [release testing](docs/releases/v1.0.0.md#validation) |

Keep Linux implementation status separate from Windows evidence. For each confirmed capability, record the model, revision, transport, reproducible observation, test coverage and remaining limitations. Keep raw private captures outside the repository.
