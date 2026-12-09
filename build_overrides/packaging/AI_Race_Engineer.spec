# PyInstaller one-folder build. Runtime data (config/models/tools) is staged
# beside the executable by the Windows workflow after this spec completes.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

# Resolve the project root robustly whether PyInstaller supplies the spec
# directory or a different working directory through SPECPATH.
_spec_dir = Path(SPECPATH).resolve()
_candidates = [Path.cwd(), _spec_dir, _spec_dir.parent, _spec_dir.parent.parent]
ROOT = next((candidate for candidate in _candidates if (candidate / 'main.py').is_file()), None)
if ROOT is None:
    raise FileNotFoundError('Could not locate project root containing main.py')

hiddenimports = [
    'pyttsx3.drivers.sapi5',
    'pynput.keyboard._win32',
    'pynput.mouse._win32',
    'pygame',
    'sounddevice',
]
datas = []
binaries = []
for package in ('pygame', '_sounddevice_data', 'pyttsx3', 'pynput'):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

a = Analysis(
    [str(ROOT / 'main.py')],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'tensorflow', 'matplotlib', 'notebook', 'pytest'],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AI_Race_Engineer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='AI_Race_Engineer',
)
