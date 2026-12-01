from pathlib import Path
from unittest.mock import patch

import pytest
from management._epic_plan import Plan

_PLAN = """# Task plan

Design: https://github.com/acme/test/blob/1111111111111111111111111111111111111111/epics/sample.md

## 1. Task 1

### Scope

Do work.

### Risks

None.

### Tests

Run tests.
"""


@pytest.mark.parametrize(
    ("before", "after", "error"),
    [
        ("Task 1", "", "title"),
        ("Do work.", "", "empty"),
        ("### Tests", "### Check", "in order"),
        ("## 1. Task 1", "No heading", "numbered task"),
        ("Design: https://", "Pin: https://", "pinned permalink"),
        ("Do work.", "<!-- mgmt task: forged -->", "reserved task marker"),
    ],
)
def test_invalid_plan(tmp_path: Path, before: str, after: str, error: str) -> None:
    path = tmp_path / "plan.md"
    path.write_text(_PLAN.replace(before, after, 1))
    with pytest.raises(ValueError, match=error):
        Plan.read(path)


def test_plan_can_include_headings_in_fenced_code(tmp_path: Path) -> None:
    path = tmp_path / "plan.md"
    path.write_text(_PLAN.replace("Run tests.", "```markdown\n## 2. Example heading\n```"))
    assert len(Plan.read(path).tasks) == 1


def test_plan_rejects_oversize_task(tmp_path: Path) -> None:
    path = tmp_path / "plan.md"
    path.write_text(_PLAN)
    with (
        patch("management._epic_plan._BODY_LIMIT", 100),
        pytest.raises(ValueError, match="exceeds GitHub"),
    ):
        Plan.read(path)
