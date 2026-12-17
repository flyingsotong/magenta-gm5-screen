# Changelog

All notable changes to Magenta GM5 Screen are recorded here. The project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

- Use the Magenta Debrief artwork as the README banner, and add close-up
  screenshots, a partial-panel example, and a README screenshot gallery
- Add the project website and contact email to the README and security guide

## [1.0.0] - 2026-12-17

First public release.

- Two-up Garmin G5-style PFD and HSI drawn on HTML canvases at the native
  320 x 240 logical resolution
- Windows bridge that reads live MSFS data through SimConnect and publishes a
  JSON state stream over SSE
- G5-style bottom menus, bug editors, Push-to-Sync, bearing pointers, roll
  pointer, unit selection, and partial-panel failure drills
- AFCS mode annunciations, selected vertical speed and airspeed, VOR bearings,
  dynamic GPS CDI scale, and magnetic variation handling
- Optional iPad WKWebView wrapper with first-run bridge address setup and a
  long-press address editor
- Simulated flight mode (`--sim`) for development and tests
- Automated bridge tests and a JavaScript syntax check
- AGPL-3.0-or-later license and third-party notices

### Known limitations

- MSFS 2024 is tested; MSFS 2020 is not
- Dual Cue flight director, message-list overlay, and GPSS hollow heading bug
  are not implemented
- The battery indication is static because MSFS does not model a G5 battery
- No prebuilt native IPA is distributed

Earlier development took place in a private working folder. Reference material
from Garmin, private device data, and signed builds are not part of this
repository.
