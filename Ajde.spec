# Explicit asset allowlist: never package instance/, .env or personal documents.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH)
datas = [(str(root / name), name) for name in ('static', 'templates', 'assets')]
datas += collect_data_files('webview')
a = Analysis(['launcher.py'], pathex=[str(root)], binaries=[], datas=datas,
             hiddenimports=['webview.platforms.edgechromium', 'tkinter', 'tkinter.messagebox'],
             hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=['pytest', 'pip_audit'], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='Ajde', debug=False,
          bootloader_ignore_signals=False, strip=False, upx=False, console=False,
          icon=str(root / 'assets' / 'ajde.ico'), version=str(root / 'installer' / 'version-info.txt'))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='Ajde')
