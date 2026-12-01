from pathlib import Path

import pytest
from management._epic_github import git
from management._epic_propose import propose_epic

from tests.conftest import BRANCH, DESIGN, DOCUMENT, Service

_DRAFT = Path("sample.md")


def _propose() -> str:
    return propose_epic(_DRAFT)


def test_conflicting_branch_and_pr_are_never_replaced(service: Service) -> None:
    _DRAFT.write_bytes(DOCUMENT)
    _propose()
    _DRAFT.write_bytes(DOCUMENT.replace(b"missing epic draft", b"missing design draft"))
    with pytest.raises(ValueError, match="refusing to overwrite"):
        _propose()
    _DRAFT.write_bytes(DOCUMENT)
    service.pulls.append(service.pulls[0].copy())
    with pytest.raises(ValueError, match="Multiple PRs"):
        _propose()
    service.pulls.pop()
    service.pulls[0]["body"] = "wrong planning instructions"
    with pytest.raises(ValueError, match="Conflicting design PR"):
        _propose()


def test_unexpected_branch_is_never_reset(service: Service) -> None:
    _DRAFT.write_bytes(DOCUMENT)
    initial = service.repo.tip()
    service.repo.push(BRANCH, "", initial)
    with pytest.raises(ValueError, match="refusing to overwrite"):
        _propose()
    assert service.repo.ref(BRANCH) == initial


def test_rewritten_default_branch_blocks_proposal_retry(service: Service) -> None:
    _DRAFT.write_bytes(DOCUMENT)
    _propose()
    head = service.repo.ref(BRANCH)
    main = "refs/heads/main"
    rewritten = git("commit-tree", "HEAD^{tree}", "-m", "Rewrite default branch").decode().strip()
    service.repo.push(main, service.repo.tip(), rewritten)
    with pytest.raises(ValueError, match="Existing design branch does not match"):
        _propose()
    assert service.repo.ref(BRANCH) == head


def test_proposal_checks_other_prs_and_branch_recovery(service: Service) -> None:
    _DRAFT.write_bytes(DOCUMENT)
    service.pulls.append({"number": 3, "head": {"repo": None}})
    service.reads["pulls/3"] = {"changed_files": 1}
    endpoint = "pulls/3/files?per_page=100"
    service.reads[endpoint] = []
    with pytest.raises(ValueError, match="Incomplete"):
        _propose()
    service.reads[endpoint] = [{"filename": DESIGN}]
    with pytest.raises(ValueError, match="claimed"):
        _propose()
    service.reads[endpoint] = [{"filename": "other"}]
    _propose()
    service.pulls.pop()
    assert _propose() == "design-pr"


def test_reject_existing_design_and_subdirectory(service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    service.approve()
    with pytest.raises(ValueError, match="exists"):
        _propose()
    monkeypatch.chdir("epics")
    with pytest.raises(ValueError, match="repository root"):
        _propose()
