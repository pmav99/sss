"""Read reviewed Markdown plans without normalizing their task keys."""

import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from management._epic_design import TITLE_LIMIT, parse_markdown, top_level_spans

TASK_MARKER = "<!-- mgmt task:"
_PIN = re.compile(r"Design: (https://github\.com/[^/\s]+/[^/\s]+/blob/([0-9a-f]{40})/(epics/[^/\s]+\.md))")
_SECTIONS = ("### Scope", "### Risks", "### Tests")
_BODY_LIMIT = 65_536


@dataclass(frozen=True)
class Task:
    title: str
    body: str


@dataclass(frozen=True)
class Plan:
    pin: str
    sha: str
    design: str
    digest: str
    tasks: tuple[Task, ...]

    def __post_init__(self) -> None:
        for pos, task in enumerate(self.tasks, 1):
            marker_size = len(self.key(pos)) + 2
            if len(task.body) + marker_size > _BODY_LIMIT:
                raise ValueError("Task body exceeds GitHub's issue limit.")

    def key(self, position: int) -> str:
        return f"{TASK_MARKER} {self.digest}:{position} -->"

    @classmethod
    def read(cls, path: Path) -> Plan:
        raw = path.read_bytes()
        lines, headings = _outline(raw.decode())
        title, first, *_ = headings
        pin_line = "\n".join(lines[title + 1 : first]).strip()
        match = _PIN.fullmatch(pin_line)
        if not match or any(lines[:title]):
            raise ValueError("Record one full pinned permalink on a `Design: <permalink>` line.")
        tasks = _tasks(lines, [*headings[1:], len(lines)])
        digest = sha256(raw).hexdigest()
        return cls(match[1], match[2], match[3], digest, tasks)


def _outline(text: str) -> tuple[list[str], list[int]]:
    if TASK_MARKER in text or "\0" in text:
        raise ValueError("Plan contains a reserved task marker or NUL.")
    lines, tokens = parse_markdown(text)
    headings = [start for start, _ in top_level_spans(tokens, {"h1", "h2", "h3"})]
    count = len(headings)
    valid_count = count >= 5 and count % 4 == 1
    if not valid_count or lines[headings[0]] != "# Task plan":
        raise ValueError("Use `# Task plan` and at least one numbered task with Scope, Risks, and Tests.")
    return lines, headings


def _tasks(lines: list[str], bounds: list[int]) -> tuple[Task, ...]:
    tasks: list[Task] = []
    for pos, offset in enumerate(range(0, len(bounds) - 1, 4), 1):
        tasks.append(_task(lines, bounds[offset : offset + 5], pos))
    return tuple(tasks)


def _task(lines: list[str], bounds: list[int], position: int) -> Task:
    start, *sections, end = bounds
    prefix = f"## {position}. "
    title = lines[start].removeprefix(prefix).strip()
    if not lines[start].startswith(prefix) or not 0 < len(title) <= TITLE_LIMIT:
        raise ValueError(
            f"Task {position} needs a title of 1-{TITLE_LIMIT} characters and consecutive numbering."
        )
    headings = tuple(lines[index] for index in sections)
    preamble = lines[start + 1 : sections[0]]
    if headings != _SECTIONS or any(preamble):
        raise ValueError(f"Task {position} must contain Scope, Risks, and Tests in order.")
    for first, after in zip(sections, bounds[2:], strict=False):
        if not any(line.strip() for line in lines[first + 1 : after]):
            raise ValueError(f"Task {position} has an empty {lines[first]} section.")
    return Task(title, "\n".join(lines[start + 1 : end]).strip())
