# Contributing to K664 Linux

## Report a detection problem

Include the keyboard model, connection mode, Linux distribution, Python version, USB ID and revision from `python3 -m k664 scan`. Describe what you expected and what actually happened. A receiver ID alone cannot establish which keyboard is paired.

Keep personal snapshots, USB captures, device serial numbers and vendor installers out of issues and commits. For a settings change, share the offset and the two values only if you are comfortable doing so. The `diff` command compares two saved files offline.

## Verify a change

Run from the repository root with Python 3.10 or later.

```sh
python3 -B -m unittest discover -v
python3 -B build.py
python3 K664.pyz --version
git diff --check
```

For interface changes, run `python3 -B -m tests.render` in a GTK desktop session. It uses simulated responses. The separate `tests.live_view` module queries real hardware. Keep it out of unattended test runs.

If adding a runtime file, update the allowlist in `build.py`. Keep settings snapshots and test data out of the application archive. Add a regression test for each new failure mode.

## Hardware scope

Preserve model and interface checks. Keep discovery passive, and keep identification separate from settings changes. Document observations in [PROTOCOL.md](PROTOCOL.md) with the revision and connection used. Distinguish tested behavior from hypotheses based on similar keyboards.
