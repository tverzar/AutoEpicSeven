"""Read only saved bindings. Never instantiate a config or contact a device."""

import hashlib
import json
import sqlite3
from ipaddress import IPv4Address
from pathlib import Path

import msgspec

from module.config.utils import alas_instance, filepath_config
from module.device.method.utils import get_serial_pair


def _db_path(name):
    from module.config_alasio.adapter import _ensure_env

    _ensure_env()
    from alasio.config.table.base import AlasioConfigDB

    return Path(AlasioConfigDB.config_file(name))


def profile_available(name):
    if not isinstance(name, str) or not name or Path(name).name != name:
        return False
    if name in alas_instance(include_default=False):
        return True
    path = _db_path(name)
    return path.is_file() and not path.is_symlink()


def _decode_group(raw):
    if not isinstance(raw, bytes):
        return {}
    value = msgspec.msgpack.decode(raw)
    return value if isinstance(value, dict) else {}


def _read_db_profile(name, path):
    stat = path.stat()
    data = path.read_bytes()
    # SQLite records every committed transaction in its header/file stat, so a
    # save followed by a revert still produces a new version.
    version = (stat.st_ino, stat.st_mtime_ns, hashlib.sha256(data).hexdigest())

    rows = {}
    uri = path.as_uri() + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            cursor = conn.execute(
                'SELECT "task", "group", "value" FROM "config" '
                'WHERE ("task"=? AND "group"=?) OR ("task"=? AND "group"=?)',
                ("Device", "Emulator", "Alas", "Game"),
            )
            rows = {(task, group): value for task, group, value in cursor}
        except sqlite3.OperationalError as error:
            if "no such table" not in str(error):
                raise
        finally:
            conn.close()
    except (sqlite3.Error, OSError) as error:
        raise ValueError("unavailable profile") from error

    emulator = _decode_group(rows.get(("Device", "Emulator")))
    game = _decode_group(rows.get(("Alas", "Game")))
    serial = emulator.get("Serial", "auto")
    game_client = game.get("GameClient", "android")
    if game_client != "android" or not isinstance(serial, str):
        serial = None
    return serial, version


def read_profile(name):
    if not isinstance(name, str) or not name or Path(name).name != name:
        raise ValueError("unavailable profile")
    path = _db_path(name)
    if path.is_file() and not path.is_symlink():
        return _read_db_profile(name, path)

    path = Path(filepath_config(name))
    if path.is_symlink() or name not in alas_instance(include_default=False):
        raise ValueError("unavailable profile")
    stat = path.stat()
    data = path.read_bytes()
    emulator = json.loads(data)["Alas"]["Emulator"]
    serial = emulator["Serial"]
    if emulator.get("GameClient", "android") != "android" or not isinstance(serial, str):
        serial = None
    # Atomic replacement or a save followed by a revert also invalidates a receipt.
    version = (stat.st_ino, stat.st_mtime_ns, hashlib.sha256(data).hexdigest())
    return serial, version


def launch_binding(name):
    try:
        return read_profile(name)[0]
    except (OSError, ValueError, TypeError, KeyError, RecursionError, msgspec.DecodeError):
        return None


def endpoints(serial):
    """Conservative overlap of explicit ADB addresses and known emulator aliases."""
    if not serial:
        return set()
    paired, _ = get_serial_pair(serial)
    address = paired or serial
    try:
        host, port = address.split(":")
        ip = IPv4Address(host)
        number = int(port)
    except ValueError:
        return set()
    if ip.is_unspecified or ip.is_multicast or not 0 < number <= 65535 or str(number) != port:
        return set()
    if ip.is_loopback:
        host = "127.0.0.1"
        if number == 7555:  # May redirect to any MuMu12 instance.
            return set()
    # Connection.detect_device compares MuMu candidates by port alone, even
    # across hosts. Two configured ports may converge on a third available one.
    if 16384 <= number <= 17408:
        return {(None, n) for n in range(number - 2, number + 3) if 16384 <= n <= 17408}
    return {(host, number)}
