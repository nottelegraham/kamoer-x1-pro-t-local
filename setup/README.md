# Sentinel X1 Setup — for Mac and Windows owners

A one-time wizard that sets up your Kamoer X1 Pro-T pump for the Sentinel
Kamoer X1 Bridge Home Assistant add-on. It hasn't been tested on a real pump
yet — if anything looks wrong on screen, stop and say what step you're on
and what it says.

Jump to: [Mac](#mac) · [Windows](#windows)

## Mac

### What you need

- A Mac
- An Ethernet cable for internet (a USB-C-to-Ethernet adapter or an iPhone
  plugged in by USB also works) — a Mac can't share Wi-Fi to Wi-Fi
- Python 3 — macOS usually already has it; check in Terminal with
  `python3 --version`. If that fails, install it from
  [python.org](https://www.python.org/downloads/macos/)

### Steps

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

## Windows

### What you need

- A Windows 10 or 11 PC with Wi-Fi. No network cable needed — Windows can
  share its Wi-Fi as a hotspot.
- Python 3 from [python.org](https://www.python.org/downloads/windows/).
  On the first installer screen, tick **Add python.exe to PATH**, then click
  **Install Now**.

### Steps

1. **Get the code.** Open
   https://github.com/nottelegraham/kamoer-x1-pro-t-local, click the green
   **Code** button, then **Download ZIP**. Right-click the downloaded file
   and choose **Extract All**. (Or clone the repo if you use Git.)

2. **Double-click `Start Sentinel X1 Setup.bat`** in the unzipped folder.
   - If Windows says "Windows protected your PC", click **More info**, then
     **Run anyway**.
   - Click **Yes** when Windows asks to allow changes. The tool needs this to
     turn the hotspot on and off and change the hosts file and firewall, and
     it undoes everything when it's done.

3. A black window installs what the tool needs (the first time takes a
   minute). Keep it open until you're done.

4. Your browser opens on its own. Follow the five screens.

**If double-clicking doesn't work:** click Start, type `cmd`, right-click
**Command Prompt** and choose **Run as administrator**, then run:
```
cd %USERPROFILE%\Downloads\kamoer-x1-pro-t-local-main\setup
py -3 -m pip install -r requirements.txt
py -3 sentinel_x1_setup.py
```
(If you unzipped it somewhere else, use that path instead.)
