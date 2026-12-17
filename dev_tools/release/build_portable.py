"""Build a portable Windows bundle: sources + bundled Python + dependencies + start.bat.

    python dev_tools/release/build_portable.py --version 0.1.0-en --out D:/release [--ref origin/master]

The bundle needs nothing installed: unzip and run ``start.bat``. It is built from the
git tree at ``--ref`` (committed files only) and the interpreter of the current virtual
environment, so run it from a working ``.venv``.
"""
import argparse
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXCLUDE_TREE = ('tests', 'testing_records', 'docs', 'README.assets', 'dev_tools/testing', 'webapp')
SKIP_DIRS = {'__pycache__', 'test', 'tests', 'idlelib', 'turtledemo', 'ensurepip'}

START_BAT = r"""@echo off
setlocal
cd /d "%~dp0"
title AutoEpicSeven (English client)
echo Starting AutoEpicSeven. A browser tab opens when the web UI is ready.
echo Close this window to stop it.
start "" /b cmd /c "timeout /t 6 /nobreak >nul & start http://127.0.0.1:22367"
"%~dp0python\python.exe" gui.py --host 127.0.0.1 --port 22367
pause
"""

README = """AutoEpicSeven - portable build for the English client
======================================================

1. Unzip anywhere (a path without non-Latin letters is safest).
2. Start your emulator (MuMu / BlueStacks / LDPlayer ...) with Epic Seven installed,
   game language set to English, screen 1280x720.
3. Double-click start.bat. The web UI opens at http://127.0.0.1:22367
4. In the UI: alas -> AES Settings -> Emulator: set Serial (see the hint there, e.g.
   MuMu 12 = 127.0.0.1:16384 / 16416 / 16448, or "auto"), Game Server = OVERSEA-Play,
   In-game Text Language = English. Enable the tasks you want and press Start.

Language of the web UI: pick it on the Home page (English, Русский, ...).
What works on the English client: see ENGLISH_CLIENT.md.
Nothing is installed or downloaded; delete the folder to remove it.
"""


def sh(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def copy_tree(src: Path, dst: Path):
    def ignore(_, names):
        return [n for n in names if n in SKIP_DIRS or n.endswith('.pyc')]
    shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--version', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--ref', default='HEAD')
    ap.add_argument('--no-zip', action='store_true')
    args = ap.parse_args()

    name = f'AutoEpicSeven-EN-{args.version}-windows'
    out = Path(args.out) / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    # 1. committed sources
    tar = Path(args.out) / f'{name}.tar'
    pathspec = ['.'] + [f':(exclude){p}' for p in EXCLUDE_TREE]
    sh('git', 'archive', '--format=tar', '-o', str(tar), args.ref, '--', *pathspec, cwd=ROOT)
    with tarfile.open(tar) as t:
        t.extractall(out)
    tar.unlink()

    # 2. interpreter + dependencies of the current environment
    home = Path(sys.base_prefix)
    copy_tree(home, out / 'python')
    for junk in ('Doc', 'include', 'libs', 'tcl', 'Scripts'):
        shutil.rmtree(out / 'python' / junk, ignore_errors=True)
    site = Path(sys.prefix) / 'Lib' / 'site-packages'
    dst_site = out / 'python' / 'Lib' / 'site-packages'
    copy_tree(site, dst_site)
    for f in dst_site.glob('_virtualenv*'):
        f.unlink()
    for f in dst_site.glob('*.pth'):
        if 'virtualenv' in f.read_text(errors='ignore'):
            f.unlink()

    # 3. configuration for a fresh machine
    deploy = (ROOT / 'config' / 'deploy.template.yaml').read_text(encoding='utf-8')
    for old, new in (
        ('AutoUpdate: true', 'AutoUpdate: false'),
        ('InstallDependencies: true', 'InstallDependencies: false'),
        ('PythonExecutable: ./toolkit/python.exe', 'PythonExecutable: ./python/python.exe'),
        ('AdbExecutable: ./toolkit/Lib/site-packages/adbutils/binaries/adb.exe',
         'AdbExecutable: ./python/Lib/site-packages/adbutils/binaries/adb.exe'),
        ('WebuiHost: 0.0.0.0', 'WebuiHost: 127.0.0.1'),
        ('WebuiPort: 22669', 'WebuiPort: 22367'),
        ('AppAsarUpdate: true', 'AppAsarUpdate: false'),
    ):
        assert old in deploy, old
        deploy = deploy.replace(old, new)
    (out / 'config' / 'deploy.yaml').write_text(deploy, encoding='utf-8')

    # A ready profile for the English client (the web UI would otherwise ask to add one).
    import json
    profile = json.loads((ROOT / 'config' / 'template.json').read_text(encoding='utf-8'))
    emulator = profile['Alas']['Emulator']
    emulator['PackageName'] = 'OVERSEA-Play'
    emulator['GameLanguage'] = 'en'
    emulator['ScreenshotMethod'] = 'auto'  # benchmarked on first run, works on any emulator
    (out / 'config' / 'alas.json').write_text(
        json.dumps(profile, ensure_ascii=False, indent=2), encoding='utf-8')
    (out / 'start.bat').write_text(START_BAT.replace('\n', '\r\n'), encoding='ascii')
    (out / 'README-PORTABLE.txt').write_text(README, encoding='utf-8')
    for sub in ('log', 'screenshots'):
        (out / sub).mkdir(exist_ok=True)

    print(f'built {out}')
    if not args.no_zip:
        archive = Path(args.out) / f'{name}.zip'
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in sorted(out.rglob('*')):
                if p.is_file():
                    z.write(p, Path(name) / p.relative_to(out))
        print(f'zip {archive} {archive.stat().st_size / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
