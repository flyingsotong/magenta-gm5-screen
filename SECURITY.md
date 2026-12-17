# Security

Magenta GM5 Screen is a local-network tool. The bridge has no login, no API
token, and no encryption, and it listens on `0.0.0.0:8080` by default so an iPad
on the same network can connect.

## Safe use

- Run it only on a trusted local network
- Do not forward port 8080 on your router or expose it to the internet
- Use `python bridge.py --host 127.0.0.1` if only the PC needs the display
- Allow Python through Windows Firewall only for private networks
- The bridge runs with your user account's permissions

The `/event` endpoint accepts a small whitelist of simulator control events
(altitude, heading, baro, and course bugs), but those controls still change the
simulator state. Anyone who can reach the port can send them.

## Reporting a vulnerability

Report security problems privately by email to
[alan@magentadebrief.com](mailto:alan@magentadebrief.com) with "GM5 security" in
the subject. Do not open a public issue for an exploitable problem.

Include the affected commit, steps to reproduce, and the impact. The project has
no bug bounty.

## Not in scope

- A simulator or add-on installed on the same PC has its own security posture
- The display is not a certified flight instrument and is not intended for
  actual aircraft
