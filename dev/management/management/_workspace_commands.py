"""Dispatch workspace commands."""

import subprocess
import sys
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter


def create(
    name: Annotated[str, Parameter(help="New workspace name under workspaces/.")],
    role: Annotated[str, Parameter(help="Agent role from .agents/roles/.")],
    revision: Annotated[
        str, Parameter(help="Parent revision. Defaults to @- to exclude unfinished edits.")
    ] = "@-",
) -> None:
    """Run workspace setup with the selected agent role."""
    script = Path(__file__).with_name("_setup_workspace.sh")
    try:
        completed = subprocess.run(["bash", script, name, role, revision], check=False)
    except OSError as exc:
        sys.exit(str(exc))
    if completed.returncode:
        sys.exit(completed.returncode)
