"""Start an epic from a reviewed plan using durable issue reservations."""

from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast
from uuid import uuid4

from management._epic_github import Repository, check_root, git, github_fields, positive_id, request
from management._epic_parent import Parent, Record, TaskProgress
from management._epic_plan import TASK_MARKER, Plan


@dataclass(frozen=True)
class TaskIssue:
    number: int
    actor: int


@dataclass(frozen=True)
class Handoff:
    repo: Repository
    number: int
    sha: str
    design: str

    @property
    def branch(self) -> str:
        return f"refs/heads/epic/{self.number}"

    @property
    def tag(self) -> str:
        return f"refs/tags/epic-pin/{self.number}"

    def tag_header(self) -> bytes:
        name = self.tag.removeprefix("refs/tags/")
        return f"object {self.sha}\ntype commit\ntag {name}\ntagger ".encode()

    def refs(self) -> tuple[bool, bool]:
        branch = self.repo.ref(self.branch)
        tag = self.repo.ref(self.tag)
        if tag:
            self.check_tag(tag)
        if branch and (branch != self.sha or not tag):
            raise ValueError(f"Unexpected epic branch at {branch}; refusing to reset or replay it.")
        return bool(tag), bool(branch)

    def check_tag(self, tag: str) -> None:
        if git("cat-file", "-t", tag) != b"tag\n":
            raise ValueError("Expected an annotated pin tag; refusing to replace it.")
        header, _, annotation = git("cat-file", "tag", tag).partition(b"\n\n")
        expected = f"{self.design}\n".encode()
        if not header.startswith(self.tag_header()) or annotation != expected:
            raise ValueError("Existing pin tag does not match the design; refusing to replace it.")

    def finish(self, has_tag: bool, has_branch: bool) -> None:
        if not has_tag:
            ident = git("var", "GIT_COMMITTER_IDENT").rstrip(b"\n")
            annotation = f"\n\n{self.design}\n".encode()
            tag = git("mktag", stdin=b"".join((self.tag_header(), ident, annotation)))
            self.repo.push(self.tag, "", tag.decode().strip())
        if not has_branch:
            self.repo.push(self.branch, "", self.sha)
        if self.refs() != (True, True):
            raise RuntimeError("Handoff unconfirmed; rerun apply with the unchanged plan.")


@dataclass(frozen=True)
class Apply:
    parent: Parent
    plan: Plan
    number: int
    parent_id: int

    def task(self, entry: object, position: int) -> TaskIssue:
        fields = github_fields(entry)
        name = self.parent.repo.name
        repo_url = f"https://api.github.com/repos/{name}"
        if fields.get("repository_url") != repo_url or "pull_request" in fields:
            raise ValueError(f"Task {position} is not an issue in this repository.")
        body = fields.get("body")
        key = self.plan.key(position)
        if not isinstance(body, str) or not _matches_key(body, key):
            raise ValueError(f"Task {position} does not match the plan prefix.")
        number = positive_id(fields.get("number"))
        actor = positive_id(github_fields(fields.get("user")).get("id"))
        if number == self.number:
            raise ValueError("A parent cannot be its own task.")
        return TaskIssue(number, actor)

    def queue(self) -> list[TaskIssue]:
        response = self.parent.repo.api(f"issues/{self.number}/sub_issues?per_page=100", pages=True)
        if not isinstance(response, list):
            raise ValueError("Invalid direct sub-issue queue response.")
        entries = cast(list[object], response)
        if len(entries) > len(self.plan.tasks):
            raise ValueError("Direct sub-issues do not match the plan prefix.")
        tasks = [self.task(entry, pos) for pos, entry in enumerate(entries, 1)]
        if len({task.number for task in tasks}) != len(entries):
            raise ValueError("Duplicate direct sub-issue in the queue.")
        return tasks

    def save(self, head: str, record: Record, count: int, actor: int = 0) -> tuple[str, Record]:
        progress = TaskProgress(self.plan.digest, count, actor)
        updated = replace(record, nonce=uuid4().hex, tasks=progress)
        return self.parent.save(head, updated), updated

    def resume(self, head: str, record: Record, tasks: list[TaskIssue]) -> tuple[str, Record]:
        progress = record.tasks
        if progress is None:
            return head, record
        count = len(tasks)
        if progress.actor:
            if count - 1 != progress.count or tasks[-1].actor != progress.actor:
                raise ValueError(
                    "Unresolved task create; keep the plan unchanged and do not retry the POST."
                )
            return self.save(head, record, count)
        if count != progress.count:
            raise ValueError("Direct sub-issues differ from confirmed task progress.")
        return head, record

    def append(self, head: str, record: Record, tasks: list[TaskIssue]) -> list[TaskIssue]:
        if len(tasks) == len(self.plan.tasks):
            return tasks
        actor = positive_id(github_fields(request("user")).get("id"))
        for position in range(len(tasks) + 1, len(self.plan.tasks) + 1):
            # A competing apply must lose the reservation before this POST.
            head, record = self.save(head, record, position - 1, actor)
            tasks = self.create(position, tasks, actor)
            head, record = self.save(head, record, position)
        return tasks

    def create(self, position: int, tasks: list[TaskIssue], actor: int) -> list[TaskIssue]:
        task = self.plan.tasks[position - 1]
        key = self.plan.key(position)
        payload = {"title": task.title, "body": f"{key}\n\n{task.body}", "parent_issue_id": self.parent_id}
        try:
            response = self.parent.repo.api("issues", method="POST", body=payload)
        except (OSError, RuntimeError, ValueError) as exc:
            raise RuntimeError(
                f"Unconfirmed task {position}: {exc} Rerun apply with the unchanged plan."
            ) from exc
        created = self.task(response, position)
        queue = self.queue()
        if created.actor != actor or queue != [*tasks, created]:
            raise ValueError("Unconfirmed task create: response does not match the direct sub-issue queue.")
        return queue

    def run(self, head: str, record: Record) -> None:
        if record.tasks and record.tasks.digest != self.plan.digest:
            raise ValueError("Apply has started with different plan bytes; use the unchanged plan.")
        handoff = Handoff(self.parent.repo, self.number, record.sha, self.parent.path)
        has_tag, has_branch = handoff.refs()
        tasks = self.queue()
        if has_tag and len(tasks) != len(self.plan.tasks):
            raise ValueError(
                "Handoff refs exist but the queue does not match the full plan; refusing to replay it."
            )
        head, record = self.resume(head, record, tasks)
        tasks = self.append(head, record, tasks)
        if self.queue() != tasks:
            raise ValueError("Final direct sub-issue queue differs from the plan; handoff stopped.")
        handoff.finish(has_tag, has_branch)


def _matches_key(body: str, key: str) -> bool:
    return body.startswith(f"{key}\n\n") and body.count(TASK_MARKER) == 1


def apply_epic(path: Path) -> int:
    """Create or recover the parent and handoff, then return the parent issue number."""
    plan = Plan.read(path)
    check_root()
    parent = Parent.open(plan.design)
    if plan.pin != parent.url(plan.sha):
        raise ValueError("Design permalink must identify this repository.")
    head, record, parent_id = parent.confirm(plan.sha)
    Apply(parent, plan, record.number, parent_id).run(head, record)
    return record.number
