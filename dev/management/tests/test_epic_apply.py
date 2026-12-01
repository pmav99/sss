from hashlib import sha256
from pathlib import Path
from typing import cast
from unittest.mock import patch

import pytest
from management._epic_apply import Apply, Handoff, TaskIssue, apply_epic
from management._epic_github import git
from management._epic_plan import Plan

from tests.conftest import DESIGN, Service

_EPIC = "epic/1"
_BRANCH = f"refs/heads/{_EPIC}"
_TAG = "refs/tags/epic-pin/1"
_QUEUE = "issues/1/sub_issues?per_page=100"
_REPO = "https://api.github.com/repos/acme/test"
_BODY = "body"


def test_apply_creates_ordered_tasks_and_idempotent_handoff(service: Service, plan: Path) -> None:
    pin = service.repo.tip()
    plan.write_bytes(plan.read_bytes().replace(b"\n", b"\r\n"))
    digest = sha256(plan.read_bytes()).hexdigest()
    assert apply_epic(plan) == 1  # noqa: WPS204 -- exercise the same command across recovery paths.
    parent = service.issues[0]
    url = service.url(pin)
    assert f"[Design]({url}) · [Acceptance]({url}#acceptance)" in cast(str, parent[_BODY])
    assert service.tasks == service.issues[1:]
    assert [issue["title"] for issue in service.issues[1:]] == ["Task 1", "Task 2"]
    for pos, issue in enumerate(service.issues[1:], 1):
        assert cast(str, issue[_BODY]).startswith(f"<!-- mgmt task: {digest}:{pos} -->\n\n")
    tag = service.repo.ref(_TAG)  # noqa: WPS204 -- inspect the same ref across interruption cases.
    assert git("cat-file", "tag", tag).endswith(f"\n\n{DESIGN}\n".encode())
    assert service.repo.ref(_BRANCH) == pin
    assert apply_epic(plan) == 1
    assert len(service.issues) == 3  # noqa: WPS204 -- check the issue count before and after refusing writes.
    assert service.repo.ref(_TAG) == tag


def test_apply_waits_for_lost_post_and_preserves_plan(service: Service, plan: Path) -> None:
    service.timeout = "task"
    with pytest.raises(RuntimeError, match="Unconfirmed task 1"):
        apply_epic(plan)
    service.timeout = ""
    task = service.tasks.pop()
    with pytest.raises(ValueError, match="Unresolved task create"):
        apply_epic(plan)
    raw = plan.read_bytes()
    plan.write_bytes(b"\n".join((raw, b"")))
    with pytest.raises(ValueError, match="different plan bytes"):
        apply_epic(plan)
    assert not service.repo.ref(_BRANCH)
    assert len(service.issues) == 2
    service.tasks.append(task)
    plan.write_bytes(raw)
    assert apply_epic(plan) == 1
    assert len(service.issues) == 3


def test_apply_resumes_after_tag_without_recreating_tasks(service: Service, plan: Path) -> None:
    with (
        patch("management._epic_apply.Handoff.branch", "refs/heads/invalid..ref"),
        pytest.raises(RuntimeError, match="invalid refspec"),
    ):
        apply_epic(plan)
    tag = service.repo.ref(_TAG)
    assert tag
    assert not service.repo.ref(_BRANCH)
    task = service.tasks.pop()
    with pytest.raises(ValueError, match="Handoff refs exist"):
        apply_epic(plan)
    with (
        patch.object(Handoff, "refs", return_value=(False, False)),
        pytest.raises(ValueError, match="confirmed task progress"),
    ):
        apply_epic(plan)
    service.tasks.append(task)
    assert apply_epic(plan) == 1
    assert len(service.issues) == 3
    assert service.repo.ref(_TAG) == tag


@pytest.mark.parametrize("ref", [_TAG, _BRANCH])
def test_apply_never_replaces_an_unexpected_ref(service: Service, plan: Path, ref: str) -> None:
    pin = service.repo.tip()
    service.repo.push(ref, "", pin)
    with pytest.raises(ValueError, match=r"annotated pin tag|Unexpected epic branch"):
        apply_epic(plan)
    assert len(service.issues) == 1
    assert service.repo.ref(ref) == pin


def test_apply_rejects_foreign_queue(service: Service, plan: Path) -> None:
    service.tasks.append({"repository_url": "https://api.github.com/repos/acme/other"})
    with pytest.raises(ValueError, match="not an issue in this repository"):
        apply_epic(plan)
    assert len(service.issues) == 1
    assert not service.repo.ref(_TAG)


def test_apply_rejects_wrong_annotation_and_missing_confirmation(service: Service, plan: Path) -> None:
    pin = service.repo.tip()
    handoff = Handoff(service.repo, 1, pin, DESIGN)
    with pytest.raises(RuntimeError, match="Handoff unconfirmed"):
        handoff.finish(True, True)
    git("tag", "-a", "epic-pin/1", "-m", "epics/wrong.md", pin)
    tag_object = git("rev-parse", _TAG).decode().strip()
    service.repo.push(_TAG, "", tag_object)
    with pytest.raises(ValueError, match="does not match the design"):
        apply_epic(plan)
    assert not service.repo.ref(_BRANCH)


@pytest.mark.parametrize(
    ("queue", "message"),
    [(None, "Invalid direct"), ([None], "Invalid issue"), ([1, 2, 3], "plan prefix")],
)
def test_apply_rejects_malformed_queue(service: Service, plan: Path, queue: object, message: str) -> None:
    service.reads[_QUEUE] = queue
    with pytest.raises(ValueError, match=message):
        apply_epic(plan)
    assert len(service.issues) == 1


@pytest.mark.parametrize(
    ("numbers", "message"),
    [
        ([1], "own task"),
        ([2, 2], "Duplicate"),
        ([2], "prefix"),
        ([0], "positive GitHub ID"),
    ],
)
def test_apply_rejects_unexpected_task_keys(
    service: Service, plan: Path, numbers: list[int], message: str
) -> None:
    parsed = Plan.read(plan)
    for pos, number in enumerate(numbers, 1):
        key = parsed.key(pos)
        service.tasks.append(
            {"number": number, "user": {"id": 8}, "repository_url": _REPO, _BODY: f"{key}\n\n"}
        )
    if message == "prefix":
        cast(dict[str, object], service.tasks[0])[_BODY] = "edited key"
    with pytest.raises(ValueError, match=message):
        apply_epic(plan)
    assert not service.repo.ref(_TAG)


def test_apply_refuses_to_continue_if_parent_was_ignored(service: Service, plan: Path) -> None:
    service.reads[_QUEUE] = []
    with pytest.raises(ValueError, match="response does not match"):
        apply_epic(plan)
    assert len(service.issues) == 2
    assert not service.repo.ref(_TAG)


def test_apply_rereads_complete_queue_before_writing_refs(service: Service, plan: Path) -> None:
    tasks = [TaskIssue(2, 8), TaskIssue(3, 8)]
    with (
        patch.object(Apply, "queue", side_effect=[tasks, []]),
        pytest.raises(ValueError, match="Final direct sub-issue queue"),
    ):
        apply_epic(plan)
    assert len(service.issues) == 1
    assert not service.repo.ref(_TAG)
