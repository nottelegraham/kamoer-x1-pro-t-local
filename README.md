# Kamoer X1 Pro-T — Local Control & Home Assistant

Local control of the **Kamoer X1 Pro-T** WiFi dosing pump — speed, dosing,
continuous run, stop — over your LAN, with **no Kamoer cloud, no account
binding, and no hardware modification**.

This is an **interoperability** project: it lets you control a pump **you own**
on your **own network**, locally, after the manufacturer's app/cloud. It talks
to the pump's own on-device local-control server (Alibaba ALCS over CoAP) using
your device's own key.

## What it does
- Authenticates a local session to the pump (no cloud).
- Drives the motor: select speed (RPM) and run for a duration — speed x time = dose.
- Exposes a native **Home Assistant** doser device over MQTT discovery
  (Speed, Dose Volume, Dose Now, Continuous, Stop, Status) — desktop + mobile.
- Includes an app-free WiFi provisioner and the full protocol write-up.

## Quick start
1. Get your pump on 2.4 GHz WiFi (manufacturer app once, or `provisioner/`).
2. Obtain your pump's **device secret** — easiest with the Sentinel X1 Setup
   wizard in `setup/` (see `HOW TO RUN.txt`), or by hand per
   `docs/METHOD_AND_REFERENCE.md`, Section 6.
3. `cp kamoer_creds.example.json kamoer_creds.json` and fill it in.
4. `cp config.example.yaml config.yaml` and fill in MQTT + pump.
5. Test:  `python3 kamoerx1.py --host <pump-ip> auth`  ->  `LAN auth OK`
6. Run it, either:
   - **Inside Home Assistant (recommended):** install the `sentinel_kamoer_x1`
     add-on — see `sentinel_kamoer_x1/DOCS.md`. Home Assistant starts it at boot
     and restarts it if it stops working. Steps 3–4 are not needed; you enter the
     keys in the add-on's Configuration tab.
   - **On a Mac or Linux box:** `./install.sh` (venv + launchd/systemd, auto-detected)

The Home Assistant device then appears automatically via MQTT discovery. Add the
card in `homeassistant/dashboard-card.yaml` and the schedules in
`homeassistant/kamoer_doser.yaml`.

## Files
| Path | Purpose |
|---|---|
| `kamoerx1.py` | Self-contained LAN controller (auth, dose, stop, discovery) |
| `kamoer_bridge.py` | MQTT <-> pump bridge for Home Assistant |
| `sentinel_kamoer_x1/` | Home Assistant add-on (runs the bridge inside HA, watchdog restart) |
| `install.sh` | OS-aware installer for running the bridge on a Mac/Linux box |
| `scripts/sync-addon.sh` | Copies the bridge files into the add-on after you change them |
| `provisioner/provision.py` | App-free WiFi setup (local web UI + CoAP) |
| `setup/` | Sentinel X1 Setup — wizard that puts the pump on Wi-Fi and captures its device secret (double-click `Start Sentinel X1 Setup.command` on a Mac or `Start Sentinel X1 Setup.bat` on Windows; see `HOW TO RUN.txt`) |
| `homeassistant/` | Lovelace card + scheduler package |
| `docs/METHOD_AND_REFERENCE.md` | Full method, protocol, and how to find the device secret |

## Credentials & privacy
Your `kamoer_creds.json` holds your pump's **device secret** — keep it local; it
is gitignored. Never commit it or `config.yaml`.

## Status
Working: local control verified on real hardware; HA integration running.
Planned: a HACS-installable native HA custom integration with one-time
cloud-assisted pairing (so no manual secret capture) — see the doc's open items.

## Credits & license
See `ACKNOWLEDGEMENTS.md` (ffirenmatana's X2SR work; Alibaba iotkit-embedded).
Free for personal, hobby and other noncommercial use under the [PolyForm Noncommercial License 1.0.0](LICENSE). Selling this software, devices built with it, or any part of it requires written permission from TelegrahamTested.

> Not affiliated with or endorsed by Kamoer or Alibaba. For use with hardware you own.
