# Magenta GM5 Screen

A two-up, Garmin G5-style PFD and HSI for Microsoft Flight Simulator, shown on
an iPad mini as a dedicated instrument display. A small Windows bridge reads
live SimConnect data and streams it over the local network to the canvas-based
display. There is no add-on to install inside MSFS, and the display works across
aircraft.

![Magenta Debrief GM5 Screen: a G5-style PFD and HSI for Microsoft Flight Simulator on an iPad mini](docs/images/og-debrief.png)

> **Unofficial project.** Magenta GM5 Screen is not affiliated with, endorsed
> by, or sponsored by Garmin Ltd. or Microsoft Corporation. It is not a
> certified flight instrument and must not be used in an actual aircraft.

[Send feedback](https://magentadebrief.com/feedback/?app=gm5-screen) · [Tip jar](https://magentadebrief.com/donate/)

## Features

- A 320 x 240 logical PFD and HSI stacked in portrait, scaled for an 8.3-inch
  iPad mini
- Live MSFS data at about 20 Hz over local HTTP / Server-Sent Events
- G5-style menus, bug editors, Push-to-Sync, units (`hPa` / `°C` default), and
  partial-panel failure drills
- AFCS, flight-director, approach, VOR and CDI data, with a dynamic GPS CDI
  scale
- No internet connection, telemetry, or account
- Optional native iPad wrapper for a true full-screen, no-status-bar display
- A built-in `--sim` mode for development without MSFS

## Screenshots

| Two-up flight display | Partial-panel failure drill |
|:---:|:---:|
| [![Two-up PFD and HSI on an iPad](docs/images/screenshot.png)](docs/images/screenshot.png) | [![IAS failure and attitude failure with the remaining instruments live](docs/images/partial-panel.png)](docs/images/partial-panel.png) |

| PFD | HSI | Bottom menu |
|:---:|:---:|:---:|
| [![PFD close-up](docs/images/pfd.png)](docs/images/pfd.png) | [![HSI close-up](docs/images/hsi.png)](docs/images/hsi.png) | [![PFD with the G5-style four-tile bottom menu open](docs/images/pfd-menu.png)](docs/images/pfd-menu.png) |

Tap a screenshot to open the full-size image.

## Requirements

- Windows 10 or 11 with Microsoft Flight Simulator (MSFS 2024 is the tested
  version; MSFS 2020 is not verified)
- Python 3.10 or newer (tested with Python 3.13) and the Visual C++ runtime
  required by the SimConnect package
- An iPad, or any modern browser, on the same local network as the PC
- Optional native wrapper: a Mac with Xcode, XcodeGen, and your own Apple
  developer signing

## Quick start

1. Clone or download this repository, then open a terminal in the project
   folder:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Start the bridge. If MSFS is not running yet, the bridge waits and reconnects
   automatically:

   ```powershell
   python bridge.py
   ```

   The output shows `http://localhost:8080`. If Windows Defender Firewall asks,
   allow Python on private networks.

3. On the PC, open `http://localhost:8080`. On the iPad, open
   `http://<PC's-LAN-IP>:8080` in Safari, then **Share > Add to Home Screen** for
   a standalone page. The native wrapper described below removes the iPad status
   bar.

No MSFS simulator running? Use `python bridge.py --sim` to show an animated
flight, with bug and baro controls enabled.

## Using the display

- Tap outside a control box to open the G5-style four-tile menu.
- Tap a bug box (altitude, baro, heading, or course) to edit it. Drag
  horizontally like a knob, hold the `<` / `>` buttons, or tap the center value
  for Push-to-Sync.
- Open **Setup** from the HSI menu to change bearing pointers, roll pointer,
  units, display layout, or to run partial-panel failures.
- `H` cycles two-up, PFD, and HSI in a browser.
- The Setup menu stores preferences in the browser's `localStorage`.

The native app also opens the URL dialog on first launch and when you long-press
the screen for 1.6 seconds.

## Running the bridge

```powershell
python bridge.py --help
python bridge.py --port 8090
python bridge.py --host 127.0.0.1
python bridge.py --sim
python bridge.py --sim --ac da40
python bridge.py --raw
```

- `--host` defaults to `0.0.0.0` so the iPad can connect. Use
  `--host 127.0.0.1` if only the PC needs the display.
- Do not expose port 8080 to the internet. The bridge has no authentication and
  accepts simulator control events from the local network. See
  [SECURITY.md](SECURITY.md).
- `--sim` does not need MSFS or the Windows-only SimConnect package.

## Optional native iPad wrapper

The browser version works immediately. For a no-status-bar, full-screen
display, build the Swift wrapper in
[ios/GM5Screen](ios/GM5Screen/README.md). It is not distributed as a prebuilt
IPA; each user signs it with their own Apple developer team.

## Development

```powershell
python -m unittest discover -s tests -v
python scripts/check_inline_js.py
```

The automated tests start the bridge in simulated mode, check the page and
assets, read the SSE stream, and send control events. They need only Python, with
Node.js for the JavaScript syntax check. GitHub Actions runs them on Ubuntu and
Windows, and a macOS job compiles the iOS wrapper unsigned. See
[docs/testing.md](docs/testing.md) for the manual MSFS checklist.

## Project layout

- `bridge.py` — HTTP server, SimConnect bridge, SSE stream, and control events
- `index.html` — PFD and HSI drawing, menus, and browser-side interaction
- `manifest.webmanifest`, `icon-*.png`, `apple-touch-icon.png` — Home Screen web
  app assets
- `fonts/B612-Bold.ttf` — B612 Bold under the SIL Open Font License
- `ios/GM5Screen/` — optional native WKWebView wrapper
- `tests/` — automated tests
- [docs/architecture.md](docs/architecture.md) — data flow, fields, and limits
- [docs/testing.md](docs/testing.md) — manual test plan

## Limits

- This is a G5-style lookalike for procedural familiarity, not an exact
  replica. The B612 font is not Garmin's typeface. Dual Cue flight director,
  system message lists, and the GPSS hollow heading bug are not implemented.
- MSFS does not model a G5 backup battery, so the battery indication is static.
- MSFS 2020 is not verified.
- Only the iPad mini 8.3-inch layout has been tuned and tested in the native
  wrapper; other sizes scale but are untested.
- The bridge is a local-network tool, not an internet service.

## License

AGPL-3.0-or-later. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).

The SimConnect Python package used by the live Windows bridge is also
AGPL-3.0-or-later, and the B612 font is under the SIL Open Font License. The
source must therefore remain open under a compatible license.

In plain terms, AGPL is a strong copyleft license: anyone can use, modify, and
share this code, but a distributed modified version - or a modified version
offered to others as a network service - must make its source available under
the same license. It does not prevent personal use, and the repository itself
is already public.

## Design reference

The visual layout is based on the Garmin G5 Pilot's Guide for Certified
Aircraft, document 190-01112-12 Rev L. The Garmin manual and its figures are not
part of this repository.

## Feedback

If something breaks, or you wish it worked another way, tell me. The [feedback form](https://magentadebrief.com/feedback/?app=gm5-screen) comes straight to my inbox. You can also [open an issue](https://github.com/flyingsotong/magenta-gm5-screen/issues) or email [alan@magentadebrief.com](mailto:alan@magentadebrief.com).

## Supporting this

I don’t charge for this tool. If it saved you some time at the sim, you can leave a tip at [magentadebrief.com/donate](https://magentadebrief.com/donate/). It’s one-off, there’s no account, and the tool works the same whether you do or not.

## About

I’m Alan Soon. I’m a recreational pilot and I run [Magenta Debrief](https://magentadebrief.com/about/), where I write about learning to fly in Asia-Pacific and the sim gear I test. I build these tools for my own sim and give them away.

Magenta isn’t a flight school or an aircraft shop, and reviews aren’t sponsored. There are more free tools on the [Magenta tools page](https://magentadebrief.com/tools/).

---

<p align="center">
  <a href="https://magentadebrief.com">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/magenta-lockup-dark.png">
      <img src="docs/magenta-lockup-light.png" alt="Magenta Debrief" width="200">
    </picture>
  </a>
</p>

The Magenta Debrief name and logo are trademarks of Magenta Debrief and are not covered by the project’s license.
