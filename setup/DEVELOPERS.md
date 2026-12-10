# Sentinel X1 Setup — developer notes

A one-time wizard for Kamoer X1 Pro-T owners. It captures the six values the
**Sentinel Kamoer X1 Bridge** Home Assistant add-on needs — `productKey`,
`deviceName`, `deviceSecret`, LAN prefix, the pump's MAC, and its home-network
IP — using the computer's own hotspot, and writes a file to paste into the
add-on's Configuration tab.

For a Mac owner running this to set up their own pump, see `README.md`
instead. This file is for anyone changing the tool's code.

It reuses this repo's own tools: `secret-finder/find_secret.py` for the
capture, and `provisioner/provision.py` for sending the home Wi-Fi to the
pump. See `../docs/METHOD_AND_REFERENCE.md` for how the method works, and
`../secret-finder/README.md` for the manual version of the capture step.

## Run it from source

```
pip install -r requirements.txt
python3 sentinel_x1_setup.py          # Windows: asks for administrator once
sudo python3 sentinel_x1_setup.py     # Mac/Linux
```

Opens `http://127.0.0.1:<port>/<random-token>/` in the default browser.
`--demo` clicks through every screen with a pretend computer and pump —
nothing on the real machine changes. `--no-browser` skips the auto-open.

## Build the double-click app

```
pip install -r requirements.txt
pyinstaller sentinel_x1_setup.spec
```

Run this **on each target OS** — PyInstaller does not cross-compile.
Windows produces `dist/Sentinel X1 Setup.exe`; macOS produces
`dist/Sentinel X1 Setup.app`. Both are unsigned: Windows will show a
SmartScreen warning ("More info" → "Run anyway"); macOS needs the owner to
right-click → Open the first time (or the app needs notarizing).

## How it works

| File | Purpose |
|---|---|
| `sentinel_x1_setup.py` | Entry point: elevation, the watchdog process, the local web server |
| `x1setup/wizard.py` | The five-screen state machine the page polls |
| `x1setup/system_windows.py` | Mobile Hotspot, hosts file, firewall, Wi-Fi (Windows) |
| `x1setup/system_mac.py` | Internet Sharing, pf, Wi-Fi (Mac) |
| `x1setup/capture.py` | Runs `secret-finder/find_secret.py` in-process |
| `x1setup/divert.py` | Windows backup redirect (WinDivert) if the hosts-file route misses |
| `x1setup/undo.py` | Writes down every system change, with a watchdog that undoes them if the tool crashes or is closed |
| `x1setup/output.py` | Writes the add-on file, the legacy `kamoer_creds.json`, and the YAML to paste |
| `x1setup/ui/` | The browser page (Sentinel light theme) |

**Safety:** everything the tool changes on the computer (the hotspot
settings, the hosts-file line, the firewall rule, the Wi-Fi connection) is
undone when the wizard finishes, when its window is closed, or — if it
crashes — by a small watchdog process that outlives it. The pump's secret is
written only to the private output file; it is never logged, printed in
full, or sent anywhere.

## Status

Built, not yet tested against a real pump (that happens on the Mac/PC that
owns one). `--demo` has been run end to end with no console errors. The
Windows `.ps1` hotspot script has been run live (status only) on a real PC.
