"""Check GitHub releases of the fork and install the small code update.

A release carries the full portable archive (about 900 MB) and ``AES-en-vX.Y.Z-update.zip``
with the code and assets only. The update archive is applied over the install folder; the
Python runtime, the app shell and the user's config and logs are never touched.

Nothing identifying the user is sent: the request is an anonymous GET of the public API.
"""
import hashlib
import json
import os
import re
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

REPO = "tverzar/AutoEpicSeven"
RELEASES_URL = f"https://github.com/{REPO}/releases"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / "config" / "app_update.json"
CHECK_INTERVAL = 6 * 3600
MAX_UPDATE_BYTES = 400 * 1024 * 1024
# Only these paths may be replaced by an update archive.
ALLOWED_TOP = ("module", "tasks", "assets", "data")
ALLOWED_FILES = ("aes.py", "gui.py", "game_plugins.py", "ENGLISH_CLIENT.md", "config/template.json")

MODES = ("notify", "install", "never")


@dataclass(frozen=True)
class Release:
    tag: str
    version: tuple
    url: str
    asset_name: str = ""
    asset_url: str = ""
    asset_size: int = 0
    asset_sha256: str = ""


def parse_version(text) -> tuple:
    match = re.search(r"(\d+(?:\.\d+)+)", str(text or ""))
    return tuple(int(x) for x in match.group(1).split(".")) if match else ()


def format_version(version: tuple) -> str:
    return ".".join(str(x) for x in version)


def installed_version(root: Path = ROOT) -> tuple:
    """Version of the files on disk, which is newer than the running one after an update."""
    try:
        text = (root / "module" / "version.py").read_text(encoding="utf-8")
    except OSError:
        return ()
    match = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    return parse_version(match.group(1)) if match else ()


def is_portable_install(root: Path = ROOT) -> bool:
    """A git checkout is updated with git, never by this module."""
    return not (root / ".git").exists()


def release_from_api(data: dict) -> Release | None:
    version = parse_version(data.get("tag_name"))
    if not version or data.get("draft") or data.get("prerelease"):
        return None
    wanted = f"-v{format_version(version)}-update.zip"
    asset = next((a for a in data.get("assets", []) if str(a.get("name", "")).endswith(wanted)), None)
    digest = str((asset or {}).get("digest") or "")
    return Release(
        tag=str(data.get("tag_name")),
        version=version,
        url=str(data.get("html_url") or RELEASES_URL),
        asset_name=str((asset or {}).get("name") or ""),
        asset_url=str((asset or {}).get("browser_download_url") or ""),
        asset_size=int((asset or {}).get("size") or 0),
        asset_sha256=digest[7:] if digest.startswith("sha256:") else "",
    )


def fetch_latest(timeout=15) -> Release | None:
    import requests

    response = requests.get(
        API_LATEST, timeout=timeout,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "AutoEpicSeven-updater"},
    )
    response.raise_for_status()
    return release_from_api(response.json())


def _allowed(name: str) -> bool:
    parts = name.replace("\\", "/").split("/")
    if name.startswith(("/", "\\")) or ".." in parts or ":" in parts[0]:
        return False
    return parts[0] in ALLOWED_TOP or "/".join(parts) in ALLOWED_FILES


def install_update(release: Release, root: Path = ROOT, log=print) -> bool:
    """Download and apply the update archive of a release. Returns True on success."""
    if not release.asset_url or not release.asset_sha256:
        log("The release has no verified update archive; download the full build instead")
        return False
    if not 0 < release.asset_size <= MAX_UPDATE_BYTES:
        log("The update archive has an unexpected size")
        return False
    import requests

    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / release.asset_name
        sha = hashlib.sha256()
        size = 0
        with requests.get(release.asset_url, stream=True, timeout=60,
                          headers={"User-Agent": "AutoEpicSeven-updater"}) as response:
            response.raise_for_status()
            with open(archive, "wb") as file:
                for chunk in response.iter_content(1 << 20):
                    size += len(chunk)
                    if size > MAX_UPDATE_BYTES:
                        log("The update archive is too large")
                        return False
                    sha.update(chunk)
                    file.write(chunk)
        if sha.hexdigest() != release.asset_sha256:
            log("The update archive checksum does not match; nothing was changed")
            return False
        with zipfile.ZipFile(archive) as zf:
            names = [n for n in zf.namelist() if not n.endswith("/")]
            bad = [n for n in names if not _allowed(n)]
            if bad:
                log(f"The update archive contains unexpected paths ({bad[0]}); nothing was changed")
                return False
            staged = Path(tmp) / "staged"
            zf.extractall(staged)
        # version.py goes last: an interrupted copy then still reports the old version.
        order = sorted(names, key=lambda n: n.replace("\\", "/") == "module/version.py")
        for name in order:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staged / name, target)
    return True


def read_state() -> dict:
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def run_check(mode: str, logger, running: tuple, *, force=False, fetch=fetch_latest, install=install_update,
              now=time.time, root: Path = ROOT, notify=None) -> str:
    """Log the version, look for a newer release and act on ``mode``.

    Returns one of: ``never``, ``skipped``, ``uptodate``, ``available``, ``installed``,
    ``restart``, ``failed``.
    """
    logger.info(f"AutoEpicSeven English fork v{format_version(running)}")
    on_disk = installed_version(root)
    if on_disk > running:
        logger.info(f"Update v{format_version(on_disk)} is installed. Restart the app to use it")
        return "restart"
    if mode not in MODES or mode == "never":
        return "never"
    state = read_state()
    if not force and now() - float(state.get("checked_at", 0) or 0) < CHECK_INTERVAL:
        return "skipped"
    try:
        release = fetch()
    except Exception as exc:
        logger.warning(f"Could not check for updates: {exc}")
        return "failed"
    write_state({"checked_at": now(), "latest": release.tag if release else ""})
    if release is None or release.version <= running:
        logger.info("AutoEpicSeven is up to date")
        return "uptodate"
    text = f"New version v{format_version(release.version)} is available: {release.url}"
    logger.warning(text)
    if mode == "install" and is_portable_install(root):
        logger.info(f"Installing v{format_version(release.version)}")
        try:
            done = install(release, root, log=logger.warning)
        except Exception as exc:
            logger.warning(f"Update failed, nothing was changed or the files are partly updated: {exc}")
            return "failed"
        if done:
            logger.info(f"v{format_version(release.version)} installed. Restart the app to use it")
            if notify:
                notify("AutoEpicSeven updated", f"v{format_version(release.version)} installed. Restart the app.")
            return "installed"
        return "failed"
    if notify:
        notify("AutoEpicSeven update", text)
    return "available"
