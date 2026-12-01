"""Declare the epic command group without importing its handlers."""

from cyclopts import App

_STUB = "management._epic_commands:not_implemented"

epic = App(name="epic", help="Manage the epic workflow.")
epic.command("management._epic_commands:propose", help="Open a design PR without creating an issue.")
epic.command(
    "management._epic_commands:apply", help="Pin the design, create issues, and hand off the epic."
)
epic.command(_STUB, name="run-next", help="Integrate the next task.")
epic.command(_STUB, name="close", help="Verify delivery and close the epic.")
epic.command(_STUB, name="status", help="Show the epic status.")
