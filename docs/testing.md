# Testing

## Automated tests

Run from the repository root:

```powershell
python -m unittest discover -s tests -v
python scripts/check_inline_js.py
```

The tests use `--sim` and do not need MSFS or the SimConnect package. They start
the bridge on a free loopback port and check:

- the page title, canvas elements, manifest, icon, and font
- the SSE JSON fields
- a control event (`baro_up`) changes state
- wrong content types and unknown events are rejected
- command-line argument parsing and aircraft-name matching

The JavaScript check extracts the inline `<script>` from `index.html` and runs
`node --check`.

GitHub Actions runs these on Ubuntu and Windows with Python 3.10 and 3.13 and
Node 22. A separate macOS job installs XcodeGen, generates the wrapper project,
and compiles it unsigned.

## Manual MSFS checklist

Use this when changing the bridge or display software. The checked environment
on 2026-12-17 was MSFS 2024 with an iPad mini 6 (iOS 27.2.1) and the native
wrapper.

1. Start MSFS and load a flight. Start `python bridge.py`.
2. Confirm the bridge prints the local URL and the page loads on the PC.
3. Load the page on the iPad. Confirm the PFD and HSI both update at a smooth
   rate and no field shows a stale red X.
4. Check attitude, IAS, altitude, VSI, heading, turn coordinator, and slip
   against the simulator.
5. Check the 1° heading ticks, VSI bug, glidepath scale, and hollow flight
   director bars.
6. Open the four-tile PFD and HSI menus. Change heading, altitude, baro, and
   course; confirm Push-to-Sync updates the simulator.
7. Open Setup and confirm bearing-pointer selection, roll pointer, units, and
   display layout.
8. Run each partial-panel failure (ATT, IAS, ALT, HDG, NAV) and Clear All.
9. In an aircraft with GPS and a VOR, check CDI scale, bearing pointers, and
   TO/FROM.
10. Stop the bridge; confirm the display shows its failure/stale state. Restart
    the bridge and confirm it reconnects without reloading the app.

## Not covered by automation

- Live SimConnect field mapping
- Visual comparison at the 320 x 240 logical resolution
- Native iPad signing, installation, and first-run URL setup
- MSFS 2020

Those require a manual pass with the simulator. Record the simulator version,
aircraft, and iPad model in any pull request that changes data mapping or
drawing.
