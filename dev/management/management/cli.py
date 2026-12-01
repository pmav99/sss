"""Repository management entry point."""

import sys

from cyclopts import App


def main() -> None:
    """Run the repository management CLI."""
    # Root help loads no groups. Group help may load declarations, not handlers.
    # Dispatch loads only the selected handler, never its siblings.
    app = App(name="mgmt", help="Manage this repository.", help_on_error=True)
    app.command("management._epic:epic", help="Manage the epic workflow.")
    app.command("management._workspace:workspace", help="Manage Jujutsu workspaces.")
    app(sys.argv[1:] or ["--help"])
