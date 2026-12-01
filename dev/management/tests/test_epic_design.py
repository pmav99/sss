import pytest
from management._epic_design import TITLE_LIMIT, validate_design

_HEADER = "| ID | Scenario and conditions | How to verify | Pass condition |"
_ROW = "| A1 | A package is missing | Run the CLI test | Exit 2 |\n"
_TABLE = f"{_HEADER}\n|----|----|----|----|\n{_ROW}"
_DESIGN = f"# CLI reports missing packages\n\n## Acceptance\n\n{_TABLE}\n## Design\n"
_LONG_TITLE = "a" * (TITLE_LIMIT + 1)


def test_validate_draft() -> None:
    second = "| A2 | Live CLI | Run the CLI | Exit 2 |\n"
    example = "```md\n# Example\n## Acceptance\nParent: #99\n```\n"
    design = f"{_DESIGN.replace(_ROW, _ROW + second)}\n{example}"

    assert validate_design(design.replace("\n", "\r\n")) == "CLI reports missing packages"


@pytest.mark.parametrize(
    ("original", "replacement", "message"),
    [
        ("# CLI reports missing packages", "# ", "one .* title"),
        ("# CLI reports missing packages", f"# {_LONG_TITLE}", "title of 1-256 characters"),
        ("## Design", "# Another outcome", "one .* title"),
        ("## Design", "Parent: #42", "Omit the Parent:"),
        ("## Acceptance", "### Acceptance", "exactly one `## Acceptance` heading"),
        ("## Design", "## Acceptance", "exactly one `## Acceptance` heading"),
        (_TABLE, f"```md\n{_TABLE}```\n", "exactly one top-level Markdown table"),
        (_TABLE, f"{_TABLE}\n{_TABLE}", "exactly one top-level Markdown table"),
        ("Pass condition", "Pass Condition", "use these Acceptance headers"),
        (_ROW, "", "Add at least one Acceptance row"),
        ("| Exit 2 |", "|   |", "four nonempty Acceptance cells"),
        ("| Exit 2 |", "", "four nonempty Acceptance cells"),
        ("| Exit 2 |", "| Exit 2 | extra |", "four nonempty Acceptance cells"),
        ("Run the CLI test", r"CLI output \| grep error", "do not put pipe characters"),
        ("A1", "A0", "invalid Acceptance ID"),
        (_ROW, _ROW * 2, "duplicate Acceptance ID A1"),
        (_HEADER, _HEADER.replace("Scenario and conditions", "When"), "use these Acceptance headers"),
    ],
)
def test_invalid_draft(original: str, replacement: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        validate_design(_DESIGN.replace(original, replacement))
