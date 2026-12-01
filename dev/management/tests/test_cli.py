import os
import stat
import subprocess
import sysconfig
from pathlib import Path

import pytest

_EPIC = "epic"
_WORKSPACE = "workspace"
_CREATE = (_WORKSPACE, "create")
_TASK_NAME = "task-1"
_HELP = "--help"
_JJ = "jj"
_EPIC_COMMANDS = ("propose", "apply", "run-next", "close", "status")


def _run_mgmt(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    executable = Path(sysconfig.get_path("scripts")) / "mgmt"
    return subprocess.run(
        [executable, *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        cwd=cwd,
        env={**os.environ, "COLUMNS": "80", "TERM": "dumb"},
        text=True,
        check=False,
    )


def test_bare_invocation_matches_root_help() -> None:
    bare = _run_mgmt()
    explicit = _run_mgmt(_HELP)

    assert bare.returncode == explicit.returncode == 0
    assert bare.stdout == explicit.stdout
    assert "Usage: mgmt" in bare.stdout
    assert "Manage this repository." in bare.stdout
    assert _EPIC in bare.stdout
    assert _WORKSPACE in bare.stdout


def test_unknown_command_reports_usage_error() -> None:
    unknown_command = "not-a-management-command"
    invocation = _run_mgmt(unknown_command)
    output = invocation.stdout + invocation.stderr

    assert invocation.returncode != 0
    assert "Usage: mgmt" in output
    assert unknown_command in invocation.stderr
    assert "Traceback" not in output


def test_epic_help_lists_commands() -> None:
    invocation = _run_mgmt(_EPIC, _HELP)

    assert invocation.returncode == 0
    assert "Usage: mgmt epic" in invocation.stdout
    for command in _EPIC_COMMANDS:
        assert command in invocation.stdout


@pytest.mark.parametrize(
    ("command", "arg"),
    [("propose", "DRAFT"), ("apply", "PLAN")],
)
def test_design_command_help(command: str, arg: str) -> None:
    invocation = _run_mgmt(_EPIC, command, _HELP)
    assert invocation.returncode == 0
    assert f"Usage: mgmt epic {command} {arg}" in invocation.stdout


def test_workspace_help() -> None:
    group = _run_mgmt(_WORKSPACE, _HELP)
    assert group.returncode == 0
    assert "Create an isolated workspace." in group.stdout

    command = _run_mgmt(*_CREATE, _HELP)
    assert command.returncode == 0
    assert "Usage: mgmt workspace create NAME ROLE" in command.stdout
    assert "REVISION" in command.stdout


@pytest.fixture
def workspace_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("pixi", "direnv"):
        tool = tmp_path / name
        tool.write_text('#!/bin/sh\necho "${0##*/}: $*"\n')
        tool.chmod(stat.S_IRWXU)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=os.pathsep)
    repo = tmp_path / "repo"
    subprocess.run([_JJ, "git", "init", "--no-colocate", repo], check=True)
    (repo / ".gitignore").write_text("AGENTS.md\nworkspaces/\n")
    roles = repo / ".agents" / "roles"
    roles.mkdir(parents=True)
    (roles / "base.md").write_text("Base instructions\n")
    (roles / "executor.md").write_text("Role instructions\n")
    subprocess.run([_JJ, "new"], cwd=repo, check=True)
    return repo


@pytest.mark.parametrize("dirty", [False, True])
def test_workspace_create(workspace_repo: Path, dirty: bool) -> None:
    unfinished = workspace_repo / "unfinished.txt"
    if dirty:
        unfinished.write_text("First draft\n")
    created = _run_mgmt(*_CREATE, _TASK_NAME, "executor", cwd=workspace_repo / ".agents")
    assert created.returncode == 0, created.stderr
    dest = workspace_repo / "workspaces" / _TASK_NAME
    assert "pixi: install --locked" in created.stdout
    assert "direnv: allow ." in created.stdout
    assert f"Workspace ready: {dest}" in created.stdout
    assert (dest / ".jj" / "repo").is_file()
    assert (dest / "AGENTS.md").read_text() == "Base instructions\nRole instructions\n"
    assert not (dest / unfinished.name).exists()

    unfinished.write_text("New draft\n")
    subprocess.run([_JJ, "status"], cwd=workspace_repo, check=True)
    subprocess.run([_JJ, "workspace", "update-stale"], cwd=dest, check=True)
    assert not (dest / unfinished.name).exists()

    duplicate = _run_mgmt(*_CREATE, _TASK_NAME, "executor", cwd=workspace_repo)
    assert duplicate.returncode == 1
    assert "Cannot create workspace at:" in duplicate.stderr


def test_workspace_create_rejects_role_paths(tmp_path: Path) -> None:
    invocation = _run_mgmt(*_CREATE, _TASK_NAME, "../executor", cwd=tmp_path)
    assert invocation.returncode == 1
    assert "Invalid agent role: ../executor" in invocation.stderr
    assert not (tmp_path / "workspaces").exists()


def test_workspace_create_reports_missing_bash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    invocation = _run_mgmt(*_CREATE, _TASK_NAME, "executor")
    assert invocation.returncode == 1
    assert "No such file or directory: 'bash'" in invocation.stderr


@pytest.mark.parametrize("command", ["register", "repin"])
def test_removed_epic_commands_are_unknown(command: str) -> None:
    invocation = _run_mgmt(_EPIC, command)
    assert invocation.returncode != 0
    assert command in invocation.stderr
    assert "Unknown command" in invocation.stderr


@pytest.mark.parametrize("command", ["run-next", "close", "status"])
def test_epic_commands_raise_not_implemented(command: str) -> None:
    invocation = _run_mgmt(_EPIC, command)

    assert invocation.returncode != 0
    assert invocation.stderr.rstrip().endswith("NotImplementedError")
