#!/bin/bash
# Double-click this to run Sentinel X1 Setup. Safe to run more than once.
set -e
cd "$(dirname "$0")/setup"
echo "Installing what the tool needs (first run only; takes a few seconds)..."
pip3 install --quiet -r requirements.txt
echo "Starting Sentinel X1 Setup. Enter your Mac password when asked."
sudo python3 sentinel_x1_setup.py
