"""
System sleep inhibitor manager.
Prevents operating system sleep, idle suspend, and standby during long-running agent execution.
Supports Linux (systemd-inhibit) and macOS (caffeinate).
"""

import os
import sys
import shutil
import subprocess
from typing import Optional, List


def get_sleep_inhibitor_command(why: str = "Claude Code autonomous session in progress") -> Optional[List[str]]:
    """
    Returns the command prefix to inhibit system sleep based on the OS.
    """
    if sys.platform.startswith("linux"):
        if shutil.which("systemd-inhibit"):
            return [
                "systemd-inhibit",
                "--what=idle:sleep",
                "--who=Claude-Watchdog",
                f"--why={why}",
                "--mode=block",
            ]
    elif sys.platform == "darwin":
        if shutil.which("caffeinate"):
            return ["caffeinate", "-disu"]
    return None


class SleepInhibitor:
    """
    Context manager or process wrapper to inhibit system sleep.
    """
    def __init__(self, why: str = "Claude autonomous session in progress"):
        self.why = why
        self.proc: Optional[subprocess.Popen] = None

    def start(self) -> bool:
        cmd = get_sleep_inhibitor_command(self.why)
        if not cmd:
            return False

        # In Linux, if we want to run a background blocker, we can run 'sleep infinity' under systemd-inhibit
        if sys.platform.startswith("linux"):
            full_cmd = cmd + ["sleep", "infinity"]
        elif sys.platform == "darwin":
            full_cmd = ["caffeinate", "-disu"]
        else:
            return False

        try:
            self.proc = subprocess.Popen(
                full_cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
            return True
        except Exception:
            return False

    def stop(self) -> None:
        if self.proc:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=2)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None

    def is_active(self) -> bool:
        return self.proc is not None and self.proc.poll() is None
