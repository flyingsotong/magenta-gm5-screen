# Contributing

Thanks for helping improve Magenta GM5 Screen. The project is focused on
accurate, reliable G5-style PFD and HSI behavior for Microsoft Flight Simulator.

## Before you change code

- Open an issue for a new feature or a behavior change so the scope can be
  agreed first
- Keep changes small and tied to one problem
- Do not add Garmin manuals, manual screenshots, extracted Garmin images, or
  other copyrighted reference material to the repository
- Do not add personal device identifiers, Apple signing credentials, private
  network addresses, or local machine paths
- The project is licensed AGPL-3.0-or-later. By contributing, you agree that
  your contribution is provided under the same license

## Development setup

The simulation mode needs only Python:

```powershell
python bridge.py --sim --port=8090
python -m unittest discover -s tests -v
python scripts/check_inline_js.py
```

For the live bridge on Windows, install the dependency and run against MSFS:

```powershell
python -m pip install -r requirements.txt
python bridge.py
```

The native wrapper is under `ios/GM5Screen`. Its README explains the XcodeGen
and signing steps.

## What reviewers check

- Python and JavaScript syntax, plus the automated tests
- SimConnect data mapping and unit conversions, using the checklist in
  `docs/testing.md`
- Visual accuracy against the Garmin G5 Pilot's Guide, without committing its
  images
- No regressions in the iPad layout, control events, or reconnect behavior

For any change to polling, units, or event handling, include the simulator
version, aircraft, and manual result in your pull request. The `--sim` path is
the regression harness; the live path still needs a flight test.

## Coding notes

- The display is intentionally a single HTML file with no build step
- Keep the bridge's SSE payload stable. Additive fields are fine; renaming or
  removing fields needs a migration note
- Use US spelling in user-facing text
- Keep commit messages imperative and specific
