"""Dispatch epic workflow commands."""

import sys
from pathlib import Path


def propose(draft: Path) -> None:
    """Open a design PR without creating a parent issue."""
    from management._epic_propose import propose_epic

    try:
        url = propose_epic(draft)
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(str(exc))
    sys.stdout.write(f"Design PR: {url}\n")


def apply(plan: Path) -> None:
    from management._epic_apply import apply_epic

    try:
        number = apply_epic(plan)
    except (OSError, RuntimeError, ValueError) as exc:
        sys.exit(str(exc))
    sys.stdout.write(f"Parent issue: #{number}\n")


def not_implemented() -> None:
    """Reject execution until the selected epic command is implemented."""
    raise NotImplementedError
