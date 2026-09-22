"""
Command-line interface for claude-watchdog.
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path

from . import __version__
from .supervisor import WatchdogSupervisor, find_claude_pids
from .transcript import find_transcript_file


def cmd_watch(args):
    """Watches an existing session."""
    session_id = args.session_id
    project_dir = Path(args.project_dir or os.getcwd()).resolve()
    log_file = Path(args.log).resolve() if args.log else (project_dir / "watchdog-claude.log")

    supervisor = WatchdogSupervisor(
        session_id=session_id,
        project_dir=project_dir,
        log_file=log_file,
        check_interval=args.interval,
        auto_resume=not args.no_auto_resume,
        inhibit_sleep=not args.no_inhibit,
        opus_model=args.model,
    )
    supervisor.run()


def cmd_status(args):
    """Reports status of Claude sessions, watchdogs, sleep inhibitors, and system RAM."""
    print("=" * 70)
    print(f" Claude Watchdog v{__version__} - Environment Status")
    print("=" * 70)

    # 1. Claude Processes
    claude_pids = find_claude_pids()
    print(f"\n[ Claude Code Processes ] ({len(claude_pids)} active)")
    if claude_pids:
        for pid in claude_pids:
            try:
                cmd = subprocess.check_output(
                    ["ps", "-p", str(pid), "-o", "pid=,user=,%cpu=,%mem=,stat=,args="],
                    text=True
                ).strip()
                print(f"  {cmd}")
            except Exception:
                pass
    else:
        print("  No active Claude Code processes found.")

    # 2. Watchdog daemons
    print("\n[ Active Watchdog Daemons ]")
    try:
        out = subprocess.check_output(
            ["pgrep", "-fa", "claude-watchdog|watchdog-claude"],
            text=True
        ).strip()
        lines = [l for l in out.splitlines() if str(os.getpid()) not in l]
        if lines:
            for l in lines:
                print(f"  {l}")
        else:
            print("  No watchdog daemons running.")
    except Exception:
        print("  No watchdog daemons running.")

    # 3. Sleep Inhibitors
    print("\n[ System Sleep Inhibitors ]")
    try:
        out = subprocess.check_output(
            ["pgrep", "-fa", "systemd-inhibit.*Claude|caffeinate"],
            text=True
        ).strip()
        if out:
            for l in out.splitlines():
                print(f"  {l}")
        else:
            print("  No Claude sleep inhibitors currently active.")
    except Exception:
        print("  None active.")

    # 4. Memory / Swap metrics
    print("\n[ Host Memory & Swap ]")
    try:
        mem_out = subprocess.check_output(["free", "-h"], text=True).strip()
        for line in mem_out.splitlines():
            print(f"  {line}")
    except Exception:
        print("  Unable to query host memory.")
    print("=" * 70)


def cmd_stop(args):
    """Stops watchdog daemons."""
    print("Stopping claude-watchdog processes...")
    try:
        subprocess.run(["pkill", "-f", "claude-watchdog watch"], check=False)
        print("Watchdog processes stopped.")
    except Exception as e:
        print(f"Error stopping watchdogs: {e}")


def main():
    parser = argparse.ArgumentParser(
        prog="claude-watchdog",
        description="Autonomous Agent Supervisor, Sleep Inhibitor & Auto-Resumer for Claude Code."
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # watch
    watch_p = subparsers.add_parser("watch", help="Watch and supervise a Claude session")
    watch_p.add_argument("session_id", help="Session ID / UUID to supervise")
    watch_p.add_argument("-p", "--project-dir", help="Project directory (default: current working dir)")
    watch_p.add_argument("-l", "--log", help="Path to write log file (default: ./watchdog-claude.log)")
    watch_p.add_argument("-i", "--interval", type=int, default=30, help="Check interval in seconds (default: 30)")
    watch_p.add_argument("--model", default="claude-opus-5-5", help="Subagent Opus model override (default: claude-opus-5-5)")
    watch_p.add_argument("--no-auto-resume", action="store_true", help="Do not relaunch if Claude dies")
    watch_p.add_argument("--no-inhibit", action="store_true", help="Do not inhibit OS sleep")
    watch_p.set_defaults(func=cmd_watch)

    # status
    status_p = subparsers.add_parser("status", help="Show system status, sessions, and memory")
    status_p.set_defaults(func=cmd_status)

    # stop
    stop_p = subparsers.add_parser("stop", help="Stop running watchdog processes")
    stop_p.set_defaults(func=cmd_stop)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
