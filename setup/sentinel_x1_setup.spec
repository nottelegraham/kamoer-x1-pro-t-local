# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Sentinel X1 Setup. Run from this folder:
#   pyinstaller sentinel_x1_setup.spec
# Windows -> dist/Sentinel X1 Setup.exe   Mac -> dist/Sentinel X1 Setup.app
# (build each on its own OS; PyInstaller does not cross-compile)
import sys
from PyInstaller.utils.hooks import collect_data_files

datas = [
    ('x1setup/ui', 'x1setup/ui'),
    ('x1setup/hotspot.ps1', 'x1setup'),
    ('../secret-finder/find_secret.py', '.'),
    ('../secret-finder/kamoer_capture_proxy.py', '.'),
    ('../secret-finder/mqtt_decode.py', '.'),
    ('../provisioner/provision.py', '.'),
    ('../kamoerx1.py', '.'),
]
binaries = []
if sys.platform == 'win32':
    datas += collect_data_files('pydivert', subdir='windivert_dll')

a = Analysis(
    ['sentinel_x1_setup.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=['pydivert'] if sys.platform == 'win32' else [],
    hookspath=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='Sentinel X1 Setup',
    console=False,
    uac_admin=(sys.platform == 'win32'),   # ask for elevation once, up front
    icon=None,
)

if sys.platform == 'darwin':
    app = BUNDLE(
        exe,
        name='Sentinel X1 Setup.app',
        bundle_identifier='dev.telegrahamtested.sentinelx1setup',
        info_plist={
            'NSHumanReadableCopyright': 'TelegrahamTested',
            'LSBackgroundOnly': False,
        },
    )
