"""Validate epic designs independently of the CLI."""

import re
from collections.abc import Iterator, Set

from markdown_it import MarkdownIt
from markdown_it.token import Token

TITLE_LIMIT = 256
_HEADERS = ("ID", "Scenario and conditions", "How to verify", "Pass condition")

type _TableSpan = tuple[int, list[int]]


def parse_markdown(document: str) -> tuple[list[str], list[Token]]:
    text = document.replace("\r\n", "\n").replace("\r", "\n")
    return text.split("\n"), MarkdownIt().enable("table").parse(text)


def top_level_spans(tokens: list[Token], tags: Set[str]) -> Iterator[tuple[int, int]]:
    for token in tokens:
        if token.level == 0 and token.tag in tags and token.map is not None:
            start, end = token.map
            yield start, end


def _cells(line: str, location: str) -> tuple[str, ...]:
    if r"\|" in line:
        raise ValueError(f"{location}: do not put pipe characters in Acceptance cells.")
    inner_line = line.strip().removeprefix("|").removesuffix("|")
    return tuple(cell.strip() for cell in inner_line.split("|"))


def _acceptance_section(lines: list[str], tokens: list[Token]) -> range:
    headings = [start for start, _ in top_level_spans(tokens, {"h1", "h2"})]
    sections = [start for start in headings if lines[start].rstrip() == "## Acceptance"]
    if len(sections) != 1:
        raise ValueError("Use exactly one `## Acceptance` heading.")
    start = sections[0]
    end = next((heading for heading in headings if heading > start), len(lines))
    return range(start + 1, end)


def _acceptance_rows(lines: list[str], tokens: list[Token]) -> range:
    section = _acceptance_section(lines, tokens)
    tables: list[_TableSpan] = []
    for token in tokens:
        if token.type == "table_open" and token.map is not None and token.map[0] in section:
            tables.append((token.level, token.map))
    if len(tables) != 1 or tables[0][0] != 0:
        raise ValueError("Add exactly one top-level Markdown table under `## Acceptance`.")

    _, (start, end) = tables[0]
    line_number = start + 1
    location = f"Line {line_number}"
    if _cells(lines[start], location) != _HEADERS:
        headers = " | ".join(_HEADERS)
        raise ValueError(f"{location}: use these Acceptance headers: {headers}.")
    if start + 2 >= end:
        raise ValueError("Add at least one Acceptance row below the header separator.")
    return range(start + 2, end)


def _row_id(line: str, location: str) -> str:
    cells = _cells(line, location)
    if len(cells) != len(_HEADERS) or not all(cells):
        raise ValueError(f"{location}: use four nonempty Acceptance cells; no pipes inside cells.")
    acceptance_id = cells[0]
    if not re.fullmatch(r"A[1-9][0-9]*", acceptance_id):
        raise ValueError(f"{location}: invalid Acceptance ID {acceptance_id!r}; use A1, A2, and so on.")
    return acceptance_id


def _validate_rows(lines: list[str], tokens: list[Token]) -> None:
    seen: set[str] = set()
    for index in _acceptance_rows(lines, tokens):
        line_number = index + 1
        location = f"Line {line_number}"
        acceptance_id = _row_id(lines[index], location)
        if acceptance_id in seen:
            raise ValueError(f"{location}: duplicate Acceptance ID {acceptance_id}.")
        seen.add(acceptance_id)


def _outcome_title(lines: list[str], tokens: list[Token]) -> tuple[int, str]:
    titles: list[tuple[int, str]] = []
    for idx, token in enumerate(tokens):
        if token.tag == "h1" and token.level == 0 and token.map is not None:
            titles.append((token.map[0], tokens[idx + 1].content))
    if len(titles) == 1:
        number, title = titles[0]
        if 0 < len(title) <= TITLE_LIMIT and lines[number].startswith("# "):
            return number, title
    raise ValueError(f"Use one `# <observable outcome>` title of 1-{TITLE_LIMIT} characters.")


def validate_design(document: str) -> str:
    """Validate a parent-free design and return its outcome title."""
    lines, tokens = parse_markdown(document)
    _, title = _outcome_title(lines, tokens)
    for start, end in top_level_spans(tokens, {"p"}):
        if any(line.startswith("Parent:") for line in lines[start:end]):
            raise ValueError("Omit the Parent: field from the design.")
    _validate_rows(lines, tokens)
    return title
