from pathlib import Path
from unittest.mock import patch

import pytest
from management import _epic_commands as commands


def test_command_output(capsys: pytest.CaptureFixture[str]) -> None:
    with patch("management._epic_propose.propose_epic", return_value="pr-url"):
        commands.propose(Path("sample.md"))
    with patch("management._epic_apply.apply_epic", return_value=3) as apply_epic:
        commands.apply(Path("plan.md"))
        apply_epic.assert_called_once_with(Path("plan.md"))
    assert capsys.readouterr().out.splitlines() == ["Design PR: pr-url", "Parent issue: #3"]


def test_command_errors() -> None:
    with pytest.raises(SystemExit, match="No such file"):
        commands.propose(Path("missing.md"))
    with pytest.raises(SystemExit, match="No such file"):
        commands.apply(Path("missing.md"))
