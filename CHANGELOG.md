# Changelog

## 2026-12-10 — Sentinel X1 Setup (Mac setup wizard)

### Setup tool (`setup/`)
- New one-time wizard that gets a pump onto Wi-Fi and captures its device secret and LAN
  prefix, using the owner's own computer as the hotspot (Mac Internet Sharing; Windows
  Mobile Hotspot support included). Runs in the browser, five screens, and undoes its
  network changes when done. Not yet tested on a real pump.
- `Start Sentinel X1 Setup.command` (double-click launcher) and `HOW TO RUN.txt` at the top level.
- `Start Sentinel X1 Setup.bat`: double-click starter for Windows (asks for administrator
  rights, installs requirements, runs the tool). Windows steps added to `HOW TO RUN.txt` and
  `setup/README.md`; on Windows the hotspot can share Wi-Fi, so no network cable is needed.

### Provisioner (`provisioner/provision.py`)
- Can be imported by the setup tool: `kamoer_creds.json` is now optional at import, and
  `BIND_IP` picks which network the CoAP request goes out on. Running it directly still
  requires `kamoer_creds.json`.

## 2026-12-07 — Lost STOP replies no longer block dosing (add-on 1.1.1)

### Bridge (`kamoer_bridge.py`, `kamoerx1.py`)
- STOP retries now run about 3.5 s (8 tries 0.15 s apart, then 6 at 0.4 s) instead of
  1.2 s. Logs showed occasional ~1 s Wi-Fi drops where all 8 fast tries went unanswered.
- When no STOP is acknowledged on the pulse's own session, the stop sent on a new session
  now decides it: if the pump acknowledges, the motor is confirmed off and a fault latches
  only if the worst case on-time (START to that acknowledgement) breaks the overrun limit.
  `sensor.*_last_pulse` gains `first_stop_s`, `stop_fallback` and `worst_on_s`.
- No acknowledged STOP anywhere, or a pulse that errors out, still latches
  "stop not acknowledged".

### Home Assistant (`sentinel-x1/`)
- The engine's block text shows the real fault reason; it used to say "pulse overran"
  for every fault.

## 2026-11-17 — Home Assistant add-on

### Add-on (`sentinel_kamoer_x1/`)
- The bridge now runs as a Home Assistant add-on. Starts at boot; with Watchdog on, HA
  restarts it if it crashes, MQTT is down 3 min, or the pump hasn't answered for 15 min.
- Pump keys go in the add-on's Configuration tab; MQTT login comes from the Mosquitto add-on.

### Bridge (`kamoer_bridge.py`)
- A fixed pump IP is now only a starting hint: if it stops answering, the bridge finds the
  pump again by MAC. (Before, a DHCP change left the bridge stuck on the old IP.)
- Checks the pump every 60 s, so Status recovers from "offline" on its own.
- Optional health endpoint (`KAMOER_HEALTH_PORT`) and `KAMOER_DATA` folder for config,
  keys and calibration. Mac/Linux installs behave as before.

## 2026-11-15 — Sentinel X1 smart dosing + accuracy work

### Bridge (`kamoer_bridge.py`, `kamoerx1.py`)
- Pulses of 10 s or less start and stop on one LAN session, timed from the START frame,
  with a spin-wait for the last 0.5 s. macOS timer coalescing used to stretch 0.13 s pulses
  by 100–200 ms.
- Fast STOP retry (0.15 s, up to 8 tries); recorded on-time ends at the acknowledged STOP.
- `sensor.*_last_pulse` with planned vs actual on-time and the spread of the last 50 pulses.
- Overdose guard: a pulse that overruns (>1.5x and >0.2 s) or a STOP that never acks latches
  a fault (`binary_sensor.*_pulse_fault`); all doses are refused until cleared from HA.
- Manual Speed / Dose volume / Continuous controls removed from the dashboard's Bridge panel
  (they bypassed the engine's accounting and caps).

### Home Assistant (`sentinel-x1/`)
- New package + custom card (`custom:sentinel-x1-card`, views dosing / status / settings).
  Supersedes `homeassistant/kamoer_doser.yaml`; do not run both.
- Three-speed calibration (low / 200 / 350 RPM) with live countdowns, ±10 % expected ranges,
  and a 25 % sanity check before a big change is saved. All three points are required to dose.
- Pulse check with an explicit Save (preview first). Speed test tool: timed run at any RPM,
  compare with the estimate, optionally make it the low calibration point.
- Speeds shown and entered in mL/min, converted with the calibration curve.
- Minimum pulse of 2 pump-head turns: sub-turn pulses measured 0.4x–2.5x of target.
- Calibration refuses to run while the schedule is on; offers to pause it, asks to restart it
  afterwards, and alerts every 30 min while it stays off.
- Overdose guards: pH above the alarm limit pauses dosing (auto-resume after 30 min under it);
  KH above target + max daily rise pauses dosing.
- Clear calibration button. Container-days no longer reads 0 (false "container low") when not dosing.
