"""ADB discovery + device queries. Pure Python (no Qt) so it is unit-testable."""
from __future__ import annotations
import os, shutil, subprocess
from dataclasses import dataclass
from pathlib import Path
from .settings import app_dir

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
EXE = ".exe" if os.name == "nt" else ""


@dataclass(frozen=True)
class Device:
    serial: str
    state: str                     # device | unauthorized | offline | no permissions | ...
    model: str = ""
    product: str = ""
    transport_id: str = ""
    is_usb: bool = True

    @property
    def ready(self) -> bool:
        return self.state == "device"

    @property
    def label(self) -> str:
        name = self.model.replace("_", " ") or self.serial
        return f"{name} ({self.serial})"

    @property
    def hint(self) -> str:
        return {
            "device": "Ready",
            "unauthorized": "Unlock the phone and accept the 'Allow USB debugging' prompt",
            "offline": "Offline - replug the USB cable or toggle USB debugging",
            "no permissions": "No USB permission - install the phone's USB driver",
        }.get(self.state, self.state)


def parse_devices(output: str) -> list[Device]:
    """Parse `adb devices -l` output."""
    devices: list[Device] = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state, rest = parts[0], parts[1], parts[2:]
        if state == "no" and rest and rest[0].startswith("permissions"):
            state, rest = "no permissions", [r for r in rest[1:] if ":" in r and not r.startswith("(")]
        kv = {}
        for tok in rest:
            if ":" in tok:
                k, v = tok.split(":", 1)
                kv[k] = v
        devices.append(Device(
            serial=serial, state=state,
            model=kv.get("model", ""), product=kv.get("product", ""),
            transport_id=kv.get("transport_id", ""),
            is_usb=("usb" in kv) or (":" not in serial),
        ))
    return devices


def find_tool(name: str, configured: str = "") -> str | None:
    """Locate adb/scrcpy: configured path > bundled tools/ > PATH."""
    if configured and Path(configured).is_file():
        return configured
    root = app_dir() / "tools"
    for c in (root / name / f"{name}{EXE}", root / "scrcpy" / f"{name}{EXE}",
              root / "platform-tools" / f"{name}{EXE}", root / f"{name}{EXE}"):
        if c.is_file():
            return str(c)
    return shutil.which(name)


class AdbError(RuntimeError):
    pass


class Adb:
    def __init__(self, adb_path: str):
        self.path = adb_path

    def run(self, args: list[str], serial: str | None = None, timeout: float = 8.0) -> str:
        cmd = [self.path] + (["-s", serial] if serial else []) + args
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                               creationflags=CREATE_NO_WINDOW, errors="replace")
        except subprocess.TimeoutExpired as e:
            raise AdbError(f"adb timed out: {' '.join(args)}") from e
        except OSError as e:
            raise AdbError(f"cannot run adb: {e}") from e
        if r.returncode != 0:
            raise AdbError((r.stderr or r.stdout).strip() or f"adb exit {r.returncode}")
        return r.stdout

    def version(self) -> str:
        out = self.run(["version"])
        return out.splitlines()[0] if out else "unknown"

    def start_server(self) -> None:
        self.run(["start-server"], timeout=20)

    def devices(self) -> list[Device]:
        return parse_devices(self.run(["devices", "-l"]))

    def device_info(self, serial: str) -> dict[str, str]:
        script = ("getprop ro.product.manufacturer;getprop ro.product.model;"
                  "getprop ro.build.version.release;getprop ro.build.version.sdk;wm size")
        lines = self.run(["shell", script], serial=serial).splitlines()
        lines += [""] * (5 - len(lines))
        sizes = [l for l in lines[4:] if ":" in l]                    # "Physical size: ..", "Override size: .."
        pick = next((l for l in sizes if "Override" in l), sizes[0] if sizes else "")
        size = pick.split(":")[-1].strip()
        return {"Manufacturer": lines[0].strip(), "Model": lines[1].strip(),
                "Android": lines[2].strip(), "SDK": lines[3].strip(), "Resolution": size}
