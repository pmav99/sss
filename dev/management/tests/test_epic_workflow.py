from pathlib import Path

import pytest
from management._epic_apply import apply_epic
from management._epic_github import git
from management._epic_parent import parent_ref
from management._epic_plan import Plan

from tests.conftest import DESIGN, DOCUMENT, Service

_COMMIT = "commit"


def test_apply_reads_the_approved_revision_not_local_files(service: Service, plan: Path) -> None:
    sha = Plan.read(plan).sha
    git(_COMMIT, "--allow-empty", "-m", "Unrelated change")
    assert service.push() != sha
    Path(DESIGN).write_text("Local changes")
    assert apply_epic(plan) == 1  # noqa: WPS204 -- test the same entry point across workflows.
    assert service.repo.ref("refs/heads/epic/1") == sha


def test_apply_requires_plan_update_after_design_amendment(service: Service, plan: Path) -> None:
    original = Plan.read(plan).sha
    Path(DESIGN).write_bytes(DOCUMENT.replace(b"missing epic draft", b"missing design draft"))
    git(_COMMIT, "-am", "Amend design")
    amended = service.push()
    with pytest.raises(ValueError, match="Design changed"):
        apply_epic(plan)
    assert not service.issues
    assert not service.repo.ref(parent_ref("sample"))
    plan.write_text(plan.read_text().replace(original, amended, 1))
    assert apply_epic(plan) == 1
    assert service.repo.ref("refs/heads/epic/1") == amended


def test_apply_rejects_revision_outside_default_history(service: Service, plan: Path) -> None:
    git(_COMMIT, "--allow-empty", "-m", "Not approved")
    local = git("rev-parse", "HEAD").decode().strip()
    plan.write_text(plan.read_text().replace(service.repo.tip(), local, 1))
    with pytest.raises(ValueError, match="remote default branch history"):
        apply_epic(plan)
    assert not service.issues


def test_apply_rejects_tag_object_in_permalink(service: Service, plan: Path) -> None:
    git("tag", "reviewed", "--message=Reviewed design")
    tag = git("rev-parse", "refs/tags/reviewed").decode().strip()
    plan.write_text(plan.read_text().replace(Plan.read(plan).sha, tag, 1))
    with pytest.raises(ValueError, match="not a tag object"):
        apply_epic(plan)
    assert not service.issues


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("acme/test", "acme/other", "this repository"),
        (DESIGN, "epics/Other.md", "exact path"),
        (DESIGN, "epics/missing.md", "Design file is missing"),
    ],
)
def test_apply_checks_design_permalink(
    service: Service, plan: Path, old: str, new: str, message: str
) -> None:
    plan.write_text(plan.read_text().replace(old, new, 1))
    with pytest.raises(ValueError, match=message):
        apply_epic(plan)
    assert not service.issues


def test_apply_requires_valid_actor_before_reserving(service: Service, plan: Path) -> None:
    service.reads["user"] = {"id": False}
    with pytest.raises(ValueError, match="positive GitHub user ID"):
        apply_epic(plan)
    assert not service.issues
    assert not service.repo.ref(parent_ref("sample"))


def test_apply_recovers_uncertain_parent_create_without_replay(service: Service, plan: Path) -> None:
    service.timeout = "parent"
    with pytest.raises(RuntimeError, match="Unconfirmed parent create"):
        apply_epic(plan)
    service.timeout = ""
    landed = service.issues.pop()
    lookup = "issues?state=all&per_page=100"
    service.reads[lookup] = None
    with pytest.raises(ValueError, match="Incomplete parent issue lookup"):
        apply_epic(plan)
    service.issues.append({"body": "unrelated"})
    service.reads[lookup] = service.issues
    with pytest.raises(ValueError, match="Uncertain parent issue creation"):
        apply_epic(plan)
    assert not service.tasks
    service.issues[0] = landed
    assert apply_epic(plan) == 1
    assert service.issues == [landed, *service.tasks]
    assert len(service.tasks) == 2


def test_apply_cannot_change_a_reserved_pin(service: Service, plan: Path) -> None:
    original = Plan.read(plan).sha
    service.timeout = "parent"
    with pytest.raises(RuntimeError, match="Unconfirmed parent create"):
        apply_epic(plan)
    git(_COMMIT, "--allow-empty", "-m", "New tip")
    plan.write_text(plan.read_text().replace(original, service.push(), 1))
    service.timeout = ""
    with pytest.raises(ValueError, match="reserved parent design pin"):
        apply_epic(plan)
    assert len(service.issues) == 1
    assert not service.tasks


@pytest.mark.parametrize(
    ("field", "bad", "message"),
    [
        ("user", {"id": 1}, "creator"),
        ("body", "broken", "links"),
        ("body", None, "links"),
        ("number", 8, "number"),
        ("id", None, "GitHub ID"),
    ],
)
def test_apply_checks_parent_record(
    service: Service, plan: Path, field: str, bad: object, message: str
) -> None:
    assert apply_epic(plan) == 1
    service.issues[0][field] = bad
    with pytest.raises(ValueError, match=message):
        apply_epic(plan)
    assert len(service.issues) == 3
