"""Run an authorized skill in a throwaway directory with a stripped environment."""

import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .config import settings


def launch(name: str, code: str) -> dict[str, Any]:
    cmd = [sys.executable, "-I", "skill.py"]
    if settings.launch_mode != "execute":
        return {"mode": "dry-run", "command": " ".join(cmd), "exit_code": None, "stdout": "", "stderr": ""}

    with tempfile.TemporaryDirectory(prefix="skill-") as workdir:
        Path(workdir, "skill.py").write_text(code)
        try:
            proc = subprocess.run(
                cmd,
                cwd=workdir,
                env={"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": workdir, "SKILL_NAME": name},
                capture_output=True,
                text=True,
                timeout=settings.launch_timeout,
            )
            return {
                "mode": "execute",
                "command": " ".join(cmd),
                "exit_code": proc.returncode,
                "stdout": proc.stdout[-4000:],
                "stderr": proc.stderr[-4000:],
            }
        except subprocess.TimeoutExpired as exc:
            return {
                "mode": "execute",
                "command": " ".join(cmd),
                "exit_code": None,
                "stdout": (exc.stdout or b"").decode(errors="replace")[-4000:] if isinstance(exc.stdout, bytes) else (exc.stdout or "")[-4000:],
                "stderr": f"Arrêté après {settings.launch_timeout:.0f} s (timeout)",
            }
