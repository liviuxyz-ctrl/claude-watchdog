"""
Utilities for finding and parsing Claude Code transcripts and projects.
"""

import os
import re
import json
from pathlib import Path
from typing import Optional, Dict, Any, List


def get_claude_home() -> Path:
    """Returns ~/.claude Path."""
    return Path.home() / ".claude"


def project_slug_from_path(project_path: Path) -> str:
    """
    Claude encodes project paths with leading hyphen and hyphens replacing slashes.
    e.g. /home/user/project -> -home-user-project
    """
    abs_str = str(project_path.resolve())
    return abs_str.replace("/", "-")


def find_transcript_file(session_id: str, project_dir: Optional[Path] = None) -> Optional[Path]:
    """
    Finds the session jsonl file in ~/.claude/projects/
    """
    claude_home = get_claude_home()
    projects_dir = claude_home / "projects"

    if project_dir:
        slug = project_slug_from_path(project_dir)
        candidate = projects_dir / slug / f"{session_id}.jsonl"
        if candidate.exists():
            return candidate

    # Search all projects
    if projects_dir.exists():
        matches = list(projects_dir.glob(f"*/{session_id}.jsonl"))
        if matches:
            return matches[0]

    return None


def inspect_last_transcript_events(transcript_file: Path, lines_count: int = 50) -> Dict[str, Any]:
    """
    Tail parses the last N lines of a transcript JSONL to detect rate limits, errors, or model.
    """
    if not transcript_file.exists():
        return {"status": "file_not_found"}

    result = {
        "rate_limited": False,
        "reset_time_hint": None,
        "model": None,
        "last_activity_type": None,
        "last_message": None,
    }

    try:
        with open(transcript_file, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
            recent_lines = lines[-lines_count:] if len(lines) > lines_count else lines

            for line in reversed(recent_lines):
                line_str = line.strip()
                if not line_str:
                    continue
                try:
                    data = json.loads(line_str)
                    if not result["last_activity_type"] and "type" in data:
                        result["last_activity_type"] = data["type"]

                    # Model detection
                    msg = data.get("message", {})
                    if isinstance(msg, dict) and msg.get("model") and not result["model"]:
                        result["model"] = msg.get("model")

                    # Rate limit or quota detection
                    text_blob = line_str.lower()
                    if any(term in text_blob for term in ["rate_limit", "rate limit", "usage limit", "resets at", "overloaded", "429"]):
                        result["rate_limited"] = True
                        time_match = re.search(r"(\d{1,2}:\d{2}\s*(?:am|pm|eest|utc)?)", line_str, re.I)
                        if time_match:
                            result["reset_time_hint"] = time_match.group(1)

                except Exception:
                    continue

    except Exception as e:
        result["error"] = str(e)

    return result
