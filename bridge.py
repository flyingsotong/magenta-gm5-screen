# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Alan Soon

"""GM5 Screen bridge: serves the display and streams MSFS data over SSE.

Setup (Windows, 64-bit Python):
    pip install -r requirements.txt
    python bridge.py              # then open http://localhost:8080
    python bridge.py --raw        # print raw values once a second for calibration
    python bridge.py --host 127.0.0.1   # local browser only

Mac / offline test (no MSFS or SimConnect needed):
    python3 bridge.py --sim       # streams simulated flight data and handles bug/baro clicks

On the iPad: open http://<this PC's LAN IP>:8080 (allow Python through the firewall).
"""
import argparse, json, queue, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import cos, degrees, sin
from pathlib import Path

PORT = 8080
HOST = "0.0.0.0"
RATE = 20            # updates per second
PITCH_SIGN = -1      # if nose-up shows nose-down, flip to 1
BANK_SIGN = -1       # if the horizon banks the wrong way, flip to 1
RAW = False
SIM = False
SIM_AC = "c172"
HTML = Path(__file__).with_name("index.html")
ROOT = Path(__file__).resolve().parent
ASSETS = {
    "/manifest.webmanifest": (ROOT / "manifest.webmanifest", "application/manifest+json"),
    "/icon-192.png": (ROOT / "icon-192.png", "image/png"),
    "/icon-512.png": (ROOT / "icon-512.png", "image/png"),
    "/apple-touch-icon.png": (ROOT / "apple-touch-icon.png", "image/png"),
    "/fonts/B612-Bold.ttf": (ROOT / "fonts" / "B612-Bold.ttf", "font/ttf"),
}

EVENTS = {
    "baro_up": "KOHLSMAN_INC",
    "baro_down": "KOHLSMAN_DEC",
    "baro_sync": "BAROMETRIC",
    "baro_set": "KOHLSMAN_SET",
    "hdg_up": "HEADING_BUG_INC",
    "hdg_down": "HEADING_BUG_DEC",
    "hdg_sync": "HEADING_BUG_SET",
    "hdg_set": "HEADING_BUG_SET",
    "alt_up": "AP_ALT_VAR_INC",
    "alt_down": "AP_ALT_VAR_DEC",
    "alt_sync": "AP_ALT_VAR_SET_ENGLISH",
    "alt_set": "AP_ALT_VAR_SET_ENGLISH",
    "crs_up": "VOR1_OBI_INC",
    "crs_down": "VOR1_OBI_DEC",
    "crs_set": "VOR1_SET",
}

STATE = {"pitch": 0, "bank": 0, "ias": 0, "alt": 0, "vs": 0, "hdg": 0,
         "slip": 0, "gs": 0, "baro": 29.92, "altbug": None,
         "trk": 0, "turn": 0, "hdgbug": None, "cdi": None, "gsdev": None,
         "crs": None, "navsrc": "gps", "dist": None, "tofrom": 0,
         "wdir": None, "wspd": None, "tas": None,
         "fd": False, "fdp": None, "fdb": None, "ap": False, "yd": False,
         "aplat": None, "aplatArm": None, "apvert": None, "apvertArm": None,
         "oat": None, "brg": None, "brgSrc": None,
         "brgGps": None, "brgVor1": None, "brgVor2": None,
         "cdiScale": None,
         "vsbug": None, "iasbug": None, "loc": False, "noGs": False, "bat": None,
         "ac": None, "vs0": None, "vs1": None}
AC_MATCH = (
    ("172", "c172"), ("skyhawk", "c172"), ("152", "c152"), ("da40", "da40"), ("da-40", "da40"),
    ("da62", "da62"), ("da-62", "da62"), ("bonanza", "g36"), ("g36", "g36"),
    ("208", "c208"), ("caravan", "c208"), ("corvalis", "c400"), ("400", "c400"),
    ("xcub", "xcub"), ("sr22", "sr22"),
)
COND = threading.Condition()
PAYLOAD = f"data: {json.dumps(STATE)}\n\n".encode()
EVT_Q = queue.SimpleQueue()


def match_ac(title):
    if isinstance(title, bytes):
        title = title.decode("utf-8", "ignore")
    t = str(title or "").strip("\x00 ").lower()
    for pat, key in AC_MATCH:
        if pat in t:
            return key, t
    return None, t


def publish(updates):
    global PAYLOAD
    STATE.update(updates)
    pkt = f"data: {json.dumps(STATE)}\n\n".encode()
    with COND:
        PAYLOAD = pkt
        COND.notify_all()


def fake_loop():
    print(f"Simulating flight (--sim, ac={SIM_AC})")
    baro, altbug, hdg_off, crs_off = 30.05, 2500, 20, 8
    t_start = time.monotonic()
    n = 0
    while True:
        t0 = time.perf_counter()
        while not EVT_Q.empty():
            ev, val = EVT_Q.get_nowait()
            if ev == "baro_up":
                baro = round(baro + 0.01, 2)
            elif ev == "baro_down":
                baro = round(baro - 0.01, 2)
            elif ev == "baro_sync":
                baro = 29.92
            elif ev == "baro_set" and val is not None:
                baro = round(max(27.5, min(31.5, float(val))), 2)
            elif ev == "alt_up":
                altbug += 100
            elif ev == "alt_down":
                altbug = max(0, altbug - 100)
            elif ev == "alt_sync":
                altbug = max(0, int(round(STATE["alt"] / 100.0) * 100))
            elif ev == "alt_set" and val is not None:
                altbug = max(0, int(round(float(val))))
            elif ev == "hdg_up":
                hdg_off = (hdg_off + 1) % 360
            elif ev == "hdg_down":
                hdg_off = (hdg_off - 1) % 360
            elif ev == "hdg_sync":
                hdg_off = 0
            elif ev == "hdg_set" and val is not None:
                hdg_off = (int(round(float(val))) - int(round(STATE["hdg"]))) % 360
            elif ev == "crs_up":
                crs_off = (crs_off + 1) % 360
            elif ev == "crs_down":
                crs_off = (crs_off - 1) % 360
            elif ev == "crs_set" and val is not None:
                crs_off = (int(round(float(val))) - int(round(STATE["hdg"]))) % 360
        s = time.monotonic() - t_start
        hdg = (s * 6) % 360
        publish(dict(
            pitch=6 * sin(s / 2),
            bank=20 * sin(s / 3),
            ias=100 + 15 * sin(s / 4),
            alt=2600 + 250 * sin(s / 5),
            vs=600 * sin(s / 5),
            hdg=hdg,
            trk=(hdg + 4) % 360,
            turn=2.5 * cos(s / 3),
            slip=0.5 * sin(s),
            gs=109,
            baro=baro,
            altbug=altbug,
            hdgbug=(hdg + hdg_off) % 360,
            cdi=1.2 * sin(s / 3),
            gsdev=0.8 * sin(s / 2),
            crs=(hdg + crs_off) % 360,
            navsrc="gps",
            dist=12.4,
            tofrom=1,
            wdir=250,
            wspd=10,
            tas=108,
            fd=True,
            fdp=6 * sin(s / 2) + 2,
            fdb=20 * sin(s / 3) + 4,
            ap=int(s / 8) % 2 == 0,
            yd=False,
            aplat="HDG" if int(s / 12) % 2 == 0 else "GPS",
            aplatArm="GPS" if int(s / 12) % 2 == 0 else None,
            apvert="VS",
            apvertArm="ALTS",
            oat=59,
            brg=(hdg + crs_off + 35) % 360,
            brgSrc="GPS",
            brgGps=(hdg + crs_off + 35) % 360,
            brgVor1=(hdg + 110) % 360,
            brgVor2=(hdg + 245) % 360,
            cdiScale="ENR",
            vsbug=500,
            iasbug=None,
            loc=False,
            noGs=False,
            bat=99,
            ac=SIM_AC,
            vs0=None,
            vs1=None,
        ))
        n += 1
        if RAW and n % RATE == 0:
            print("[sim]", STATE)
        time.sleep(max(0.0, 1 / RATE - (time.perf_counter() - t0)))


NUM_VARS = (
    "PLANE_PITCH_DEGREES", "PLANE_BANK_DEGREES", "AIRSPEED_INDICATED",
    "INDICATED_ALTITUDE", "VERTICAL_SPEED", "PLANE_HEADING_DEGREES_MAGNETIC",
    "TURN_COORDINATOR_BALL", "GPS_GROUND_SPEED", "KOHLSMAN_SETTING_HG",
    "AUTOPILOT_ALTITUDE_LOCK_VAR", "GPS_GROUND_TRUE_TRACK",
    "TURN_INDICATOR_RATE", "AUTOPILOT_HEADING_LOCK_DIR",
    "AUTOPILOT_FLIGHT_DIRECTOR_ACTIVE", "AUTOPILOT_FLIGHT_DIRECTOR_PITCH",
    "AUTOPILOT_FLIGHT_DIRECTOR_BANK",
    "GPS_GROUND_MAGNETIC_TRACK", "GPS_DRIVES_NAV1",
    "HSI_CDI_NEEDLE_VALID", "HSI_CDI_NEEDLE",
    "HSI_GSI_NEEDLE_VALID", "HSI_GSI_NEEDLE",
    "HSI_DISTANCE", "HSI_TF_FLAGS", "HSI_HAS_LOCALIZER",
    "NAV_HAS_LOCALIZER:1", "NAV_HAS_GLIDE_SLOPE:1",
    "NAV_HAS_NAV:1", "NAV_RADIAL:1", "NAV_HAS_NAV:2", "NAV_RADIAL:2",
    "GPS_WP_DESIRED_TRACK", "GPS_WP_BEARING", "NAV_OBS:1",
    "GPS_APPROACH_MODE", "MAGVAR",
    "AMBIENT_WIND_DIRECTION", "AMBIENT_WIND_VELOCITY", "AIRSPEED_TRUE",
    "AMBIENT_TEMPERATURE",
    "AUTOPILOT_AVAILABLE", "AUTOPILOT_MASTER", "AUTOPILOT_YAW_DAMPER",
    "AUTOPILOT_HEADING_LOCK", "AUTOPILOT_NAV1_LOCK",
    "AUTOPILOT_APPROACH_HOLD", "AUTOPILOT_BACKCOURSE_HOLD",
    "AUTOPILOT_GLIDESLOPE_HOLD", "AUTOPILOT_ALTITUDE_LOCK",
    "AUTOPILOT_VERTICAL_HOLD", "AUTOPILOT_VERTICAL_HOLD_VAR",
    "AUTOPILOT_FLIGHT_LEVEL_CHANGE", "AUTOPILOT_AIRSPEED_HOLD_VAR",
    "DESIGN_SPEED_VS0", "DESIGN_SPEED_VS1",
)


def sim_loop():
    from SimConnect import AircraftEvents, AircraftRequests, SimConnect
    while True:
        try:
            sm = SimConnect()
            aq = AircraftRequests(sm, _time=30)  # cache 30 ms; default is 2000
            ae = AircraftEvents(sm)
            print("Connected to MSFS", flush=True)
            n = 0
            ac_key, vs0, vs1, last_title = None, None, None, ""
            # Each variable gets its own data definition, but all requests are
            # issued together so SimConnect answers in one round trip. aq.get()
            # blocks roughly 10-20 ms per variable, which capped this loop at
            # about 3 Hz.
            reqs = {}
            for name in NUM_VARS:
                r = aq.find(name)
                if r is None:
                    continue
                try:
                    r._deff_test()
                except Exception:
                    continue
                reqs[name] = r
            misses = {name: 0 for name in reqs}
            cooldown = {}
            last_vals = {}
            gone = 0

            def opt(name):
                try:
                    return aq.get(name)
                except Exception:
                    return None

            while True:
                t0 = time.perf_counter()
                while not EVT_Q.empty():
                    ev, val = EVT_Q.get_nowait()
                    ev_name = EVENTS.get(ev)
                    if ev_name:
                        try:
                            fn = ae.find(ev_name)
                            if fn:
                                if ev == "hdg_sync":
                                    fn(int(round(STATE["hdg"])) % 360)
                                elif ev == "alt_sync":
                                    fn(max(0, int(round(STATE["alt"] / 100.0) * 100)))
                                elif ev == "hdg_set" and val is not None:
                                    fn(int(round(float(val))) % 360)
                                elif ev == "alt_set" and val is not None:
                                    fn(max(0, int(round(float(val)))))
                                elif ev == "crs_set" and val is not None:
                                    fn(int(round(float(val))) % 360)
                                elif ev == "baro_set" and val is not None:
                                    fn(int(round(float(val) * 33.86389 * 16)))
                                else:
                                    fn()
                        except Exception:
                            pass
                pending = [r for name, r in reqs.items() if n >= cooldown.get(name, 0)]
                for r in pending:
                    r.outData = None
                    try:
                        sm.request_data(r)
                    except Exception:
                        pass
                deadline = time.perf_counter() + 0.03
                while time.perf_counter() < deadline:
                    if all(r.outData is not None for r in pending):
                        break
                    time.sleep(0.001)
                got = sum(1 for r in pending if r.outData is not None)
                if got == 0:
                    gone += 1
                    if gone >= 20:
                        print("MSFS connection lost, reconnecting", flush=True)
                        break
                else:
                    gone = 0
                vals = dict(last_vals)
                for name, r in reqs.items():
                    if n < cooldown.get(name, 0):
                        vals[name] = None
                        continue
                    if r.outData is not None:
                        vals[name] = r.outData
                        last_vals[name] = r.outData
                        misses[name] = 0
                        cooldown.pop(name, None)
                    else:
                        misses[name] += 1
                        if misses[name] >= 50:
                            cooldown[name] = n + RATE * 5
                            misses[name] = 0
                            last_vals.pop(name, None)
                        vals[name] = last_vals.get(name)
                if n == 0 or (n % (RATE * 10) == 0 and (vals.get("AIRSPEED_INDICATED") or 0) < 2):
                    ac_key, last_title = match_ac(opt("TITLE"))
                if n % (RATE * 5) == 0:
                    r0, r1 = vals.get("DESIGN_SPEED_VS0"), vals.get("DESIGN_SPEED_VS1")
                    vs0 = round(r0 * 0.592484, 1) if r0 and r0 > 10 else None
                    vs1 = round(r1 * 0.592484, 1) if r1 and r1 > 10 else None
                raw = {k: vals.get(k) for k in (
                    "PLANE_PITCH_DEGREES", "PLANE_BANK_DEGREES", "AIRSPEED_INDICATED",
                    "INDICATED_ALTITUDE", "VERTICAL_SPEED", "PLANE_HEADING_DEGREES_MAGNETIC",
                    "TURN_COORDINATOR_BALL", "GPS_GROUND_SPEED", "KOHLSMAN_SETTING_HG",
                    "AUTOPILOT_ALTITUDE_LOCK_VAR", "GPS_GROUND_TRUE_TRACK",
                    "TURN_INDICATOR_RATE", "AUTOPILOT_HEADING_LOCK_DIR",
                    "AUTOPILOT_VERTICAL_HOLD_VAR", "AUTOPILOT_AIRSPEED_HOLD_VAR")}
                fd_raw = {k: vals.get(k) for k in (
                    "AUTOPILOT_FLIGHT_DIRECTOR_ACTIVE", "AUTOPILOT_FLIGHT_DIRECTOR_PITCH",
                    "AUTOPILOT_FLIGHT_DIRECTOR_BANK")}
                opt_slow = {k: vals.get(k) for k in (
                    "GPS_GROUND_MAGNETIC_TRACK", "GPS_DRIVES_NAV1",
                    "HSI_CDI_NEEDLE_VALID", "HSI_CDI_NEEDLE",
                    "HSI_GSI_NEEDLE_VALID", "HSI_GSI_NEEDLE",
                    "HSI_DISTANCE", "HSI_TF_FLAGS", "HSI_HAS_LOCALIZER",
                    "GPS_WP_DESIRED_TRACK", "GPS_WP_BEARING", "NAV_OBS",
                    "GPS_APPROACH_MODE", "MAGVAR",
                    "AMBIENT_WIND_DIRECTION", "AMBIENT_WIND_VELOCITY", "AIRSPEED_TRUE",
                    "AMBIENT_TEMPERATURE",
                    "AUTOPILOT_AVAILABLE", "AUTOPILOT_MASTER", "AUTOPILOT_YAW_DAMPER",
                    "AUTOPILOT_HEADING_LOCK", "AUTOPILOT_NAV1_LOCK",
                    "AUTOPILOT_APPROACH_HOLD", "AUTOPILOT_BACKCOURSE_HOLD",
                    "AUTOPILOT_GLIDESLOPE_HOLD", "AUTOPILOT_ALTITUDE_LOCK",
                    "AUTOPILOT_VERTICAL_HOLD", "AUTOPILOT_FLIGHT_LEVEL_CHANGE")}
                opt_slow["NAV_OBS"] = vals.get("NAV_OBS:1")
                opt_slow["NAV_HAS_LOCALIZER"] = vals.get("NAV_HAS_LOCALIZER:1")
                opt_slow["NAV_HAS_GLIDE_SLOPE"] = vals.get("NAV_HAS_GLIDE_SLOPE:1")
                opt_slow["NAV_HAS_NAV1"] = vals.get("NAV_HAS_NAV:1")
                opt_slow["NAV_RADIAL1"] = vals.get("NAV_RADIAL:1")
                opt_slow["NAV_HAS_NAV2"] = vals.get("NAV_HAS_NAV:2")
                opt_slow["NAV_RADIAL2"] = vals.get("NAV_RADIAL:2")
                num = lambda k: 0 if raw[k] is None else raw[k]
                magvar = opt_slow.get("MAGVAR") or 0.0
                trk_rad = opt_slow.get("GPS_GROUND_MAGNETIC_TRACK")
                if trk_rad is None:
                    trk_deg = (degrees(num("GPS_GROUND_TRUE_TRACK")) - magvar) % 360
                else:
                    trk_deg = degrees(trk_rad) % 360
                wdir_true = opt_slow.get("AMBIENT_WIND_DIRECTION")
                wdir_mag = (wdir_true - magvar) % 360 if wdir_true is not None else None
                gdn = opt_slow.get("GPS_DRIVES_NAV1")
                navsrc = "gps" if gdn else "nav" if gdn is not None else "gps"
                cdi_ok = bool(opt_slow.get("HSI_CDI_NEEDLE_VALID") and opt_slow.get("HSI_CDI_NEEDLE") is not None)
                cdi = (opt_slow["HSI_CDI_NEEDLE"] / 63.5) if cdi_ok else None
                gsdev = (opt_slow["HSI_GSI_NEEDLE"] / 59.5) if (opt_slow.get("HSI_GSI_NEEDLE_VALID") and opt_slow.get("HSI_GSI_NEEDLE") is not None) else None
                crs = degrees(opt_slow["GPS_WP_DESIRED_TRACK"]) % 360 if (navsrc == "gps" and cdi_ok and opt_slow.get("GPS_WP_DESIRED_TRACK") is not None) else (
                    opt_slow["NAV_OBS"] % 360 if (navsrc == "nav" and opt_slow.get("NAV_OBS") is not None) else None)
                dist = opt_slow.get("HSI_DISTANCE") if cdi_ok else None
                tofrom = int(opt_slow.get("HSI_TF_FLAGS") or 0) if cdi_ok else 0
                brgGps = degrees(opt_slow["GPS_WP_BEARING"]) % 360 if (
                    opt_slow.get("GPS_WP_BEARING") is not None and (cdi_ok or opt_slow.get("HSI_DISTANCE"))) else None
                brgVor1 = (opt_slow["NAV_RADIAL1"] + 180) % 360 if (
                    opt_slow.get("NAV_HAS_NAV1") and not opt_slow.get("NAV_HAS_LOCALIZER") and opt_slow.get("NAV_RADIAL1") is not None) else None
                brgVor2 = (opt_slow["NAV_RADIAL2"] + 180) % 360 if (
                    opt_slow.get("NAV_HAS_NAV2") and opt_slow.get("NAV_RADIAL2") is not None) else None
                brg = brgGps if (navsrc == "gps" and cdi_ok) else None
                brgSrc = "GPS" if brg is not None else None
                apr_mode = int(opt_slow.get("GPS_APPROACH_MODE") or 0)
                if navsrc == "gps" and cdi_ok:
                    if apr_mode == 2:
                        cdiScale = "LPV" if gsdev is not None else "LNAV"
                    elif apr_mode == 1:
                        cdiScale = "TERM"
                    elif apr_mode == 3:
                        cdiScale = "MAPR"
                    else:
                        cdiScale = "ENR"
                else:
                    cdiScale = None
                oat_c = opt_slow.get("AMBIENT_TEMPERATURE")
                oat = round(oat_c * 9 / 5 + 32, 1) if oat_c is not None else None
                is_loc = navsrc == "nav" and bool(opt_slow.get("HSI_HAS_LOCALIZER") or opt_slow.get("NAV_HAS_LOCALIZER"))
                noGs = bool(is_loc and gsdev is None)
                nav_label = "GPS" if navsrc == "gps" else ("LOC" if is_loc else "VOR")
                ap_avail = opt_slow.get("AUTOPILOT_AVAILABLE")
                has_ap = True if ap_avail is None else bool(ap_avail)
                fd = has_ap and bool(fd_raw["AUTOPILOT_FLIGHT_DIRECTOR_ACTIVE"])
                ap = has_ap and bool(opt_slow.get("AUTOPILOT_MASTER"))
                yd = has_ap and bool(opt_slow.get("AUTOPILOT_YAW_DAMPER"))
                fdp = degrees(fd_raw["AUTOPILOT_FLIGHT_DIRECTOR_PITCH"]) * PITCH_SIGN if (fd and fd_raw["AUTOPILOT_FLIGHT_DIRECTOR_PITCH"] is not None) else None
                fdb = degrees(fd_raw["AUTOPILOT_FLIGHT_DIRECTOR_BANK"]) * BANK_SIGN if (fd and fd_raw["AUTOPILOT_FLIGHT_DIRECTOR_BANK"] is not None) else None
                hdg_lock = bool(opt_slow.get("AUTOPILOT_HEADING_LOCK"))
                nav_lock = bool(opt_slow.get("AUTOPILOT_NAV1_LOCK"))
                apr_hold = bool(opt_slow.get("AUTOPILOT_APPROACH_HOLD"))
                bc_hold = bool(opt_slow.get("AUTOPILOT_BACKCOURSE_HOLD"))
                alt_lock = bool(opt_slow.get("AUTOPILOT_ALTITUDE_LOCK"))
                vs_hold = bool(opt_slow.get("AUTOPILOT_VERTICAL_HOLD"))
                flc_hold = bool(opt_slow.get("AUTOPILOT_FLIGHT_LEVEL_CHANGE"))
                gs_hold = bool(opt_slow.get("AUTOPILOT_GLIDESLOPE_HOLD"))
                aplat, aplatArm = None, None
                if has_ap:
                    if bc_hold:
                        aplat = "BC"
                    elif hdg_lock and (apr_hold or nav_lock):
                        aplat = "HDG"
                        aplatArm = nav_label
                    elif apr_hold or nav_lock:
                        aplat = nav_label
                    elif hdg_lock:
                        aplat = "HDG"
                    elif fd or ap:
                        aplat = "ROL"
                apvert, apvertArm = None, None
                v_apr_arm = ("GP" if navsrc == "gps" else "GS") if (apr_hold and not bc_hold) else None
                if has_ap:
                    if gs_hold:
                        apvert = "GP" if navsrc == "gps" else "GS"
                    elif alt_lock:
                        apvert = "ALT"
                        apvertArm = v_apr_arm
                    elif flc_hold:
                        apvert = "IAS"
                        apvertArm = v_apr_arm or ("ALTS" if raw["AUTOPILOT_ALTITUDE_LOCK_VAR"] is not None else None)
                    elif vs_hold:
                        apvert = "VS"
                        apvertArm = v_apr_arm or ("ALTS" if raw["AUTOPILOT_ALTITUDE_LOCK_VAR"] is not None else None)
                    elif fd or ap:
                        apvert = "PIT"
                        apvertArm = v_apr_arm or ("ALTS" if raw["AUTOPILOT_ALTITUDE_LOCK_VAR"] is not None else None)
                vsbug = raw["AUTOPILOT_VERTICAL_HOLD_VAR"] if (has_ap and vs_hold) else None
                iasbug = raw["AUTOPILOT_AIRSPEED_HOLD_VAR"] if (has_ap and flc_hold) else None
                # Units: angles in radians (except heading/alt bugs, wind direction and OBS in degrees), vertical speed in ft/min, ground speed in m/s.
                publish(dict(
                    pitch=degrees(num("PLANE_PITCH_DEGREES")) * PITCH_SIGN,
                    bank=degrees(num("PLANE_BANK_DEGREES")) * BANK_SIGN,
                    ias=num("AIRSPEED_INDICATED"),
                    alt=num("INDICATED_ALTITUDE"),
                    vs=num("VERTICAL_SPEED"),
                    hdg=degrees(num("PLANE_HEADING_DEGREES_MAGNETIC")) % 360,
                    slip=max(-1.0, min(1.0, num("TURN_COORDINATOR_BALL"))),
                    gs=num("GPS_GROUND_SPEED") * 1.943844,
                    baro=raw["KOHLSMAN_SETTING_HG"] or 29.92,
                    altbug=raw["AUTOPILOT_ALTITUDE_LOCK_VAR"] if has_ap else None,
                    trk=trk_deg,
                    turn=degrees(num("TURN_INDICATOR_RATE")),
                    hdgbug=raw["AUTOPILOT_HEADING_LOCK_DIR"] if has_ap else None,
                    cdi=cdi,
                    gsdev=gsdev,
                    crs=crs,
                    navsrc=navsrc,
                    dist=dist,
                    tofrom=tofrom,
                    wdir=wdir_mag,
                    wspd=opt_slow.get("AMBIENT_WIND_VELOCITY"),
                    tas=opt_slow.get("AIRSPEED_TRUE"),
                    fd=fd,
                    fdp=fdp,
                    fdb=fdb,
                    ap=ap,
                    yd=yd,
                    aplat=aplat,
                    aplatArm=aplatArm,
                    apvert=apvert,
                    apvertArm=apvertArm,
                    oat=oat,
                    brg=brg,
                    brgSrc=brgSrc,
                    brgGps=brgGps,
                    brgVor1=brgVor1,
                    brgVor2=brgVor2,
                    cdiScale=cdiScale,
                    vsbug=vsbug,
                    iasbug=iasbug,
                    loc=is_loc,
                    noGs=noGs,
                    ac=ac_key,
                    vs0=vs0,
                    vs1=vs1))
                dt = time.perf_counter() - t0
                n += 1
                if RAW and n % RATE == 0:
                    print(f"[{dt * 1000:.1f} ms] ac={ac_key or last_title!r}", raw, opt_slow)
                time.sleep(max(0.0, 1 / RATE - dt))
        except Exception as e:
            print("Waiting for MSFS...", e)
            time.sleep(3)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                last_pkt = None
                while True:
                    with COND:
                        if PAYLOAD == last_pkt:
                            COND.wait(timeout=0.5)
                        pkt = PAYLOAD
                    if pkt != last_pkt:
                        self.wfile.write(pkt)
                        self.wfile.flush()
                        last_pkt = pkt
                    else:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                return
        elif path in ("/", "/index.html"):
            body = HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path in ASSETS:
            file_path, content_type = ASSETS[path]
            try:
                body = file_path.read_bytes()
            except OSError:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(204 if path == "/favicon.ico" else 404)
            self.end_headers()

    def do_POST(self):
        if self.path.split("?", 1)[0] == "/event":
            ctype = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if ctype != "application/json":
                self.send_response(415)
                self.end_headers()
                return
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n <= 0 or n > 256:
                    raise ValueError
                data = json.loads(self.rfile.read(n))
                ev = data.get("event")
                val = data.get("value")
                if ev in EVENTS:
                    EVT_Q.put((ev, val))
                    self.send_response(204)
                    self.end_headers()
                    return
            except Exception:
                pass
        self.send_response(400)
        self.end_headers()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="GM5 Screen bridge: stream MSFS data to the GM5 PFD + HSI display."
    )
    parser.add_argument("--port", type=int, default=8080,
                        help="HTTP port (default: 8080)")
    parser.add_argument("--host", default="0.0.0.0",
                        help="bind address (default: 0.0.0.0; use 127.0.0.1 for local only)")
    parser.add_argument("--sim", action="store_true",
                        help="run a simulated flight; no MSFS or SimConnect needed")
    parser.add_argument("--raw", action="store_true",
                        help="print raw SimConnect values once a second")
    parser.add_argument("--ac", default="c172",
                        choices=("c172", "c152", "da40", "da62", "g36", "c208", "c400", "xcub", "sr22"),
                        help="simulated aircraft preset (default: c172)")
    return parser.parse_args(argv)


def main(argv=None):
    global PORT, HOST, RAW, SIM, SIM_AC
    args = parse_args(argv)
    PORT, HOST, RAW, SIM, SIM_AC = args.port, args.host, args.raw, args.sim, args.ac

    threading.Thread(target=fake_loop if SIM else sim_loop, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    srv.daemon_threads = True
    print(f"GM5 Screen running at http://localhost:{PORT}", flush=True)
    if HOST in ("0.0.0.0", "::"):
        print(f"On the iPad, open http://<this PC's LAN IP>:{PORT}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
