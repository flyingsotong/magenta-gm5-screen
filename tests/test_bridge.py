"""Smoke and unit tests for the GM5 Screen bridge.

These tests use the documented --sim mode and never require Microsoft Flight
Simulator or the Windows-only SimConnect package.
"""

# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Alan Soon

import http.client
import json
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bridge  # noqa: E402


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ArgumentAndMatchTests(unittest.TestCase):
    def test_sim_defaults(self):
        args = bridge.parse_args(["--sim"])
        self.assertTrue(args.sim)
        self.assertEqual(args.port, 8080)
        self.assertEqual(args.host, "0.0.0.0")
        self.assertEqual(args.ac, "c172")

    def test_port_accepts_equals_form(self):
        args = bridge.parse_args(["--port=8090", "--host=127.0.0.1"])
        self.assertEqual(args.port, 8090)
        self.assertEqual(args.host, "127.0.0.1")

    def test_match_ac(self):
        self.assertEqual(bridge.match_ac("Cessna 172 Skyhawk")[0], "c172")
        self.assertEqual(bridge.match_ac("DA40 NG")[0], "da40")
        self.assertIsNone(bridge.match_ac("Boeing 737")[0])


class BridgeServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.proc = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "bridge.py"),
                "--sim",
                "--host",
                "127.0.0.1",
                "--port",
                str(cls.port),
            ],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        deadline = time.time() + 8
        last_error = None
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(cls.url("/"), timeout=0.5) as response:
                    if response.status == 200:
                        return
            except (OSError, urllib.error.URLError) as exc:
                last_error = exc
                time.sleep(0.1)
        cls.tearDownClass()
        raise RuntimeError(f"bridge did not start: {last_error}")

    @classmethod
    def tearDownClass(cls):
        proc = getattr(cls, "proc", None)
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        if proc.stdout:
            proc.stdout.close()

    @classmethod
    def url(cls, path):
        return f"http://127.0.0.1:{cls.port}{path}"

    def get(self, path):
        with urllib.request.urlopen(self.url(path), timeout=3) as response:
            return response.status, response.headers, response.read()

    def stream_state(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET", "/stream")
            response = conn.getresponse()
            line = response.readline()
            self.assertTrue(line.startswith(b"data: "), line)
            return json.loads(line[6:].decode("utf-8"))
        finally:
            conn.close()

    def post_event(self, event, value=None, content_type="application/json"):
        body = json.dumps({"event": event, "value": value}).encode("utf-8")
        request = urllib.request.Request(
            self.url("/event"),
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            return response.status

    def test_page_and_assets(self):
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"<title>GM5 Screen", body)
        self.assertIn(b'id="pfd"', body)
        self.assertIn(b'id="hsi"', body)

        status, headers, manifest_body = self.get("/manifest.webmanifest")
        self.assertEqual(status, 200)
        manifest = json.loads(manifest_body)
        self.assertEqual(manifest["start_url"], "/")
        self.assertEqual(manifest["display"], "standalone")
        self.assertTrue(manifest["icons"])

        status, _, icon = self.get("/icon-192.png")
        self.assertEqual(status, 200)
        self.assertGreater(len(icon), 1000)
        status, _, font = self.get("/fonts/B612-Bold.ttf")
        self.assertEqual(status, 200)
        self.assertGreater(len(font), 10000)

    def test_sse_state_has_display_fields(self):
        state = self.stream_state()
        for key in (
            "pitch", "bank", "ias", "alt", "vs", "hdg", "trk", "slip",
            "cdi", "gsdev", "oat", "ap", "fd", "brgGps", "cdiScale",
        ):
            self.assertIn(key, state)

    def test_event_changes_baro(self):
        before = self.stream_state()["baro"]
        self.assertEqual(self.post_event("baro_up"), 204)
        deadline = time.time() + 2
        while time.time() < deadline:
            current = self.stream_state()["baro"]
            if current != before:
                self.assertAlmostEqual(current, round(before + 0.01, 2), places=2)
                return
            time.sleep(0.1)
        self.fail("baro_up did not change the simulated baro setting")

    def test_event_endpoint_rejects_wrong_content_type(self):
        with self.assertRaises(urllib.error.HTTPError) as context:
            self.post_event("baro_up", content_type="text/plain")
        self.assertEqual(context.exception.code, 415)

    def test_event_endpoint_rejects_unknown_event(self):
        with self.assertRaises(urllib.error.HTTPError) as context:
            self.post_event("not_an_event")
        self.assertEqual(context.exception.code, 400)


class CommandLineTests(unittest.TestCase):
    def test_help(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "bridge.py"), "--help"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout.lower())
        self.assertIn("--sim", result.stdout)


if __name__ == "__main__":
    unittest.main()
