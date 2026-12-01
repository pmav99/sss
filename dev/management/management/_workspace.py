"""Declare the workspace command group without importing its handlers."""

from cyclopts import App

workspace = App(name="workspace")
workspace.command("management._workspace_commands:create", help="Create an isolated workspace.")
