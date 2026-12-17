# Architecture

## Data path

```text
Microsoft Flight Simulator
        │  SimConnect
        ▼
bridge.py  ──HTTP/SSE :8080──▶  index.html (two canvases)
        ▲                              │
        └──── POST /event (controls) ──┘
```

The bridge runs at 20 Hz. It requests a fixed set of simulator variables through
the `SimConnect` Python wrapper and publishes one JSON object to all connected
`/stream` clients. The browser draws the PFD and HSI directly on two 320 x 240
logical canvases using the latest state.

The web page uses no framework, build step, or external network requests. The
only third-party asset is the B612 font.

## Files

- `bridge.py` — host process, SimConnect polling, HTTP, SSE, and event
  translation
- `index.html` — all PFD/HSI drawing, menus, and pointer/keyboard controls
- `ios/GM5Screen/` — a WKWebView shell that opens the same URL full-screen
- `tests/test_bridge.py` — standard-library tests using `--sim`
- `scripts/check_inline_js.py` — Node syntax check for the inline script

## State fields

The SSE payload uses these keys. Angles are degrees, speed is knots, altitude is
feet, and vertical speed is feet per minute unless noted.

| Field | Meaning |
|---|---|
| `pitch`, `bank` | Attitude, nose-up/right positive |
| `ias`, `gs`, `tas`, `wspd` | Indicated, ground, true airspeed, and wind speed |
| `alt`, `vs` | Indicated altitude and vertical speed |
| `hdg`, `trk`, `turn` | Heading, track, and turn rate |
| `slip` | Turn-coordinator ball position, -1 to 1 |
| `baro` | Altimeter setting in inHg |
| `altbug`, `hdgbug`, `crs` | Selected altitude, heading, and course |
| `cdi`, `gsdev` | CDI and glideslope deviations in dots |
| `navsrc`, `cdiScale` | `gps`/`nav` source and GPS CDI scale |
| `dist`, `tofrom` | Distance to waypoint and TO/FROM state |
| `wdir`, `fd`, `fdp`, `fdb` | Wind direction, flight-director active/pitch/bank |
| `ap`, `aplat`, `apvert` | Autopilot master and active lateral/vertical modes |
| `aplatArm`, `apvertArm`, `yd` | Armed lateral/vertical modes and yaw damper |
| `oat` | Outside air temperature, converted to degrees Fahrenheit |
| `brg`, `brgSrc` | Legacy GPS bearing pointer and source |
| `brgGps`, `brgVor1`, `brgVor2` | Bearing TO station for configurable pointers |
| `vsbug`, `iasbug` | Selected VS or IAS |
| `loc`, `noGs` | Localizer and no-glideslope flags |
| `bat` | Display battery percentage, or null for the default 100% |
| `ac`, `vs0`, `vs1` | Matched aircraft preset and stall speeds |

The UI also understands the legacy `brg`/`brgSrc` fields. `index.html` includes
display-side state for fields that may be absent in mock mode.

## Units and data mapping

The SimConnect package returns the following units. The bridge converts them
before putting them on the SSE stream:

- Attitude, heading, turn rate and flight-director angles: radians to degrees
- Ground speed: m/s to knots
- Vertical speed: ft/min
- `MAGVAR`: applied to true-referenced wind direction and fallback GPS ground
  track
- `AMBIENT TEMPERATURE`: Celsius to Fahrenheit
- Selected altitude uses the decimal feet SimVar value
- Baro set events convert inHg to the SimConnect 16-bit millibar encoding
- VOR bearing TO is `(NAV_RADIAL + 180) % 360`

SimVars that miss 50 polls enter a five-second cooldown and retry rather than
staying missing forever. `TITLE` is polled only on connect or while stationary
to keep the 20 Hz loop responsive in flight.

## Query parameters

- `?mock` — animated fake flight; `?mock&fly` adds interactive hand-flying
- `?page=pfd` or `?page=hsi` — one page centered
- `?ac=c172|c152|da40|g36|c208|da62|c400|xcub|sr22` — override V-speeds
- `?fail=att,ias,alt,hdg,nav,pitot` — partial-panel failures
- `?keys` — keyboard shortcuts on a live page
- `?golden=pfd|hsi` — fixed reference state for visual comparison
- `?test=1` — 320 x 240 pixel-test layout
- `?once` — one live SSE snapshot, then close
- `?kiosk` (or `?full`) — remove safe-area padding; the native wrapper uses
  this

## Controls

`POST /event` accepts JSON with `{"event": "...", "value": ...}` and rejects
anything larger than 256 bytes or with a non-JSON content type. Supported
events are the `*_up` / `*_down`, `*_sync`, and `*_set` events in `EVENTS` in
`bridge.py`.

The browser handles all UI dialogs locally. It sends only incremental control
events to the bridge; the bridge translates them to SimConnect K-events.

## Known gaps

- No dual-cue crosshair flight director, message-list indicator, or GPSS hollow
  heading bug
- Battery state is not available from MSFS
- No unit tests cover the live SimConnect variable mapping; the automated tests
  cover simulated mode, the HTTP/SSE boundary, and control event handling
- No prebuilt native IPA is distributed
- The bridge is unauthenticated; it is intended for a trusted local network
