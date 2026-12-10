# Sentinel X1 Setup — for Mac owners

A one-time wizard that sets up your Kamoer X1 Pro-T pump for the Sentinel
Kamoer X1 Bridge Home Assistant add-on. It hasn't been tested on a real pump
yet — if anything looks wrong on screen, stop and say what step you're on
and what it says.

## What you need

- A Mac
- An Ethernet cable for internet (a USB-C-to-Ethernet adapter or an iPhone
  plugged in by USB also works) — a Mac can't share Wi-Fi to Wi-Fi
- Python 3 — macOS usually already has it; check in Terminal with
  `python3 --version`. If that fails, install it from
  [python.org](https://www.python.org/downloads/macos/)

## Steps

1. **Get the code.** Easiest way: open
   https://github.com/nottelegraham/kamoer-x1-pro-t-local in your browser,
   click the green **Code** button, then **Download ZIP**. Unzip it
   (double-click the downloaded file).

2. **Open Terminal** (Applications → Utilities → Terminal) and go into the
   folder you just unzipped:
   ```
   cd ~/Downloads/kamoer-x1-pro-t-local-main/setup
   ```
   (If you unzipped it somewhere else, use that path instead.)

3. **Install what the tool needs:**
   ```
   pip3 install -r requirements.txt
   ```

4. **Plug in your Ethernet cable** (or adapter / iPhone), then start the
   wizard:
   ```
   sudo python3 sentinel_x1_setup.py
   ```
   Type your Mac's password when asked — the tool needs it to turn
   networking features on and off, and it undoes everything when it's done.

5. Your browser opens on its own. Follow the five screens.
