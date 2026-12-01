"""Create or recover a parent issue using a durable Git record."""

import json
import re
from dataclasses import asdict, dataclass, replace
from typing import cast
from uuid import uuid4

from management._epic_design import validate_design
from management._epic_github import (
    Repository,
    git,
    github_fields,
    is_integer,
    positive_id,
    request,
    slug_for,
)

_BODY = "body"
_MARKER = "<!-- mgmt registration:"


def parent_ref(slug: str) -> str:
    # Keep the existing ref and issue marker so apply finds prior reservations.
    return f"refs/heads/epic-registration/{slug}"


@dataclass(frozen=True)
class TaskProgress:
    digest: str
    count: int
    actor: int = 0

    @classmethod
    def read(cls, progress: object) -> TaskProgress | None:
        if progress is None:
            return None
        if not isinstance(progress, dict):
            raise ValueError("Invalid apply record.")
        fields = cast(dict[str, object], progress)
        digest, count, actor = (fields.get(key) for key in ("digest", "count", "actor"))
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Invalid apply plan digest.")
        if not is_integer(count) or not is_integer(actor) or min(count, actor) < 0:
            raise ValueError("Invalid apply task progress.")
        return cls(digest, count, actor)


@dataclass(frozen=True)
class Record:
    key: str
    sha: str
    creator: int
    nonce: str
    number: int = 0
    tasks: TaskProgress | None = None

    @classmethod
    def read(cls, head: str, key: str) -> Record:
        fields = github_fields(cast(object, json.loads(git("show", "-s", "--format=%B", head))))
        sha, nonce = fields.get("sha"), fields.get("nonce")
        creator, number = fields.get("creator"), fields.get("number")
        if (
            not isinstance(sha, str)
            or not isinstance(nonce, str)
            or not is_integer(creator)
            or not is_integer(number)
        ):
            raise ValueError("Invalid parent record pin, nonce, or numbers.")
        if fields.get("repinning", "") != "":
            raise ValueError("Unfinished legacy pin change; reconcile it before applying.")
        tasks = TaskProgress.read(fields.get("tasks"))
        invalid_state = creator < 1 or number < 0 or (tasks and not number)
        if invalid_state or fields.get("key") != key or not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Invalid parent record state, pin, or design key.")
        return cls(key, sha, creator, nonce, number, tasks)


@dataclass(frozen=True)
class Parent:
    repo: Repository
    path: str
    ref: str
    tip: str
    key: str

    @classmethod
    def open(cls, path: str) -> Parent:
        slug = slug_for(path)
        repo = Repository.current()
        key = f"{repo.identity}:{path}"
        return cls(repo, path, parent_ref(slug), repo.tip(), key)

    def save(self, old: str, record: Record) -> str:
        parent = old or record.sha
        message = json.dumps(asdict(record))
        tree = f"{parent}^{{tree}}"
        sha = git("commit-tree", tree, "-p", parent, "-m", message).decode().strip()
        self.repo.push(self.ref, old, sha)
        return sha

    def url(self, sha: str) -> str:
        root = self.repo.root
        return f"{root}/blob/{sha}/{self.path}"

    def block(self, record: Record) -> str:
        url = self.url(record.sha)
        return f"{_MARKER} {self.key} -->\n[Design]({url}) · [Acceptance]({url}#acceptance)"

    def issue(self, record: Record, issue: object) -> tuple[int, int]:
        fields = github_fields(issue)
        account = github_fields(fields.get("user"))
        actor = account.get("id")
        if "pull_request" in fields or not is_integer(actor) or actor != record.creator:
            raise ValueError("Parent issue creator does not match the record.")
        body = fields.get(_BODY)
        block = self.block(record)
        if not isinstance(body, str):
            body = ""
        if body.count(block) != 1 or body.count(_MARKER) != 1:
            raise ValueError("Parent issue key or design links do not match the record.")
        number = positive_id(fields.get("number"))
        if record.number not in (0, number):
            raise ValueError("Parent issue number differs from the record.")
        return number, positive_id(fields.get("id"))

    def recover(self, record: Record) -> tuple[int, int]:
        marker = f"{_MARKER} {self.key} -->"
        response = self.repo.api("issues?state=all&per_page=100", pages=True)
        if not isinstance(response, list):
            raise ValueError("Incomplete parent issue lookup.")
        matches: list[dict[str, object]] = []
        for entry in cast(list[object], response):
            issue = github_fields(entry)
            body = issue.get(_BODY)
            if isinstance(body, str) and marker in body and "pull_request" not in issue:
                matches.append(issue)
        if len(matches) != 1:
            raise ValueError("Uncertain parent issue creation; do not retry the create request.")
        return self.issue(record, matches[0])

    def create(self, sha: str, title: str) -> tuple[str, Record, object]:
        actor = github_fields(request("user")).get("id")
        if not is_integer(actor) or actor < 1:
            raise ValueError("Expected a positive GitHub user ID.")
        record = Record(self.key, sha, actor, uuid4().hex)
        head = self.save("", record)
        payload = {"title": title, _BODY: self.block(record)}
        try:
            issue = self.repo.api("issues", method="POST", body=payload)
        except (RuntimeError, OSError, ValueError) as exc:
            raise RuntimeError(
                f"Unconfirmed parent create: {exc}. Rerun apply with the unchanged plan."
            ) from exc
        return head, record, issue

    def approved_entry(self, sha: str) -> bytes:
        try:
            git("merge-base", "--is-ancestor", sha, self.tip)
        except RuntimeError as exc:
            raise ValueError("Design revision is not in the remote default branch history.") from exc
        if git("cat-file", "-t", sha) != b"commit\n":
            raise ValueError("Design revision must identify a commit, not a tag object.")
        design = git("ls-tree", sha, "--", self.path)
        if not design:
            raise ValueError("Design file is missing at the approved revision.")
        return design

    def confirm(self, sha: str) -> tuple[str, Record, int]:
        """Validate the approved design and confirm one parent before any task writes."""
        design = self.approved_entry(sha)
        title = validate_design(git("show", f"{sha}:{self.path}").decode())
        head = self.repo.ref(self.ref)
        if head:
            record = Record.read(head, self.key)
            if record.sha != sha:
                raise ValueError("Plan must match the reserved parent design pin.")
            if record.number:
                _, issue_id = self.issue(record, self.repo.api(f"issues/{record.number}"))
                return head, record, issue_id
            number, issue_id = self.recover(record)
        else:
            if design != git("ls-tree", self.tip, "--", self.path):
                raise ValueError("Design changed on the remote default branch; update and review the plan.")
            head, record, issue = self.create(sha, title)
            number, issue_id = self.issue(record, issue)
        updated = replace(record, number=number)
        return self.save(head, updated), updated, issue_id
