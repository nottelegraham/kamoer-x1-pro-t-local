# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Sentinel X1 Setup: one-time wizard that captures a Kamoer X1 Pro-T's details."""
import os, sys

VERSION = '1.0.0'

FROZEN = bool(getattr(sys, 'frozen', False))
HERE = os.path.dirname(os.path.abspath(__file__))
# Bundled exe: files are unpacked under sys._MEIPASS. From source: the repo.
REPO = getattr(sys, '_MEIPASS', None) or os.path.dirname(os.path.dirname(HERE))

# Reuse the repo's own tools instead of copying them.
for _p in (REPO, os.path.join(REPO, 'secret-finder'), os.path.join(REPO, 'provisioner')):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)


def resource(*parts):
    base = os.path.join(REPO, 'x1setup') if FROZEN else HERE
    return os.path.join(base, *parts)
