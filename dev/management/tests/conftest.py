from collections.abc import Callable, Mapping
from pathlib import Path
from typing import cast, final

import pytest
from management._epic_github import Body, Repository, git
from management._epic_propose import propose_epic

DESIGN = "epics/sample.md"
DOCUMENT = (Path(__file__).resolve().parents[3] / "epics/draft/missing-draft-help.md").read_bytes()
REPO_ID = 19
_ID = "id"
BRANCH = "refs/heads/epic-design/sample"
_TASK = "\n## {number}. Task {number}\n\n### Scope\n\nDo work.\n\n### Risks\n\nNone.\n\n### Tests\n\nRun tests.\n"


type Route = Callable[[Mapping[str, str | int]], object]


@final
class Service:
    def __init__(self, repo: Repository) -> None:
        self.repo = repo
        self.issues: list[dict[str, object]] = []
        self.pulls: list[dict[str, object]] = []
        self.tasks: list[object] = []
        self.reads: dict[str, object] = {
            "user": {_ID: 8},
            "pulls?state=open&per_page=100": self.pulls,
            "issues?state=all&per_page=100": self.issues,
            "issues/1/sub_issues?per_page=100": self.tasks,
        }
        self._writes: dict[tuple[str, str], Route] = {
            ("POST", "pulls"): self.open_pr,
            ("POST", "issues"): self.open_issue,
        }
        self.timeout = ""

    def request(
        self, endpoint: str, *, pages: bool = False, body: Body = None, method: str = "GET"
    ) -> object:
        path = endpoint.removeprefix("repos/acme/test/")
        if body is None:
            assert pages == ("per_page=" in path)
            return self.reads[path]
        return self._writes[method, path](body)

    def open_pr(self, body: Mapping[str, str | int]) -> object:
        branch = cast(str, body["head"])
        sha = self.repo.ref(f"refs/heads/{branch}")
        head = {"sha": sha, "repo": {_ID: REPO_ID}, "ref": branch}
        self.pulls.append(
            {
                "number": 9,
                "head": head,
                "base": {"ref": "main"},
                "body": body["body"],
                "html_url": "design-pr",
            }
        )
        return self.pulls[-1]

    def open_issue(self, body: Mapping[str, str | int]) -> object:
        number = len(self.issues) + 1
        issue: dict[str, object] = {
            "number": number,
            _ID: 1000 + number,
            "user": {_ID: 8},
            "repository_url": "https://api.github.com/repos/acme/test",
            **body,
        }
        kind = "parent"
        parent_id = body.get("parent_issue_id")
        if parent_id is not None:
            kind = "task"
            parent = self.issues[0]
            assert parent_id == parent[_ID]
            self.tasks.append(issue)
        self.issues.append(issue)
        self.reads[f"issues/{number}"] = issue
        if self.timeout == kind:
            raise RuntimeError("lost response")
        return issue

    def approve(self) -> str:
        draft = Path("sample.md")
        draft.write_bytes(DOCUMENT)
        assert propose_epic(draft) == propose_epic(draft) == "design-pr"
        assert len(self.pulls) == 1
        assert not self.issues
        assert draft.read_bytes() == DOCUMENT
        assert (
            self.pulls[0]["body"]
            == f"After merge, use `epic-plan` with the approved permalink to `{DESIGN}`."
        )
        head = self.repo.ref(BRANCH)
        git("merge", "--no-ff", "-m", "Approve design", head)
        return self.push()

    def push(self) -> str:
        git("push", self.repo.origin, "HEAD:main")
        return self.repo.tip()

    def url(self, sha: str) -> str:
        root = self.repo.root
        return f"{root}/blob/{sha}/{DESIGN}"


def _checkout(directory: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    remote = str(directory / "remote.git")
    git("init", "--bare", remote)
    checkout = directory / "checkout"
    checkout.mkdir()
    monkeypatch.chdir(checkout)
    git("init", "-b", "main")
    git("config", "user.email", "tester@example.org")
    git("config", "user.name", "Tester")
    git("config", "commit.gpgsign", "false")
    return remote


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    remote = _checkout(tmp_path, monkeypatch)
    git("commit", "--allow-empty", "-m", "initial")
    repo = Repository(remote, "acme/test", "https://github.com/acme/test", "main", REPO_ID)
    api = Service(repo)
    api.push()
    monkeypatch.setattr(Repository, "current", lambda: repo)
    monkeypatch.setattr("management._epic_github.request", api.request)
    monkeypatch.setattr("management._epic_parent.request", api.request)
    monkeypatch.setattr("management._epic_apply.request", api.request)
    return api


@pytest.fixture
def plan(service: Service) -> Path:
    pin = service.url(service.approve())
    path = Path("plan.md")
    tasks = "".join(_TASK.format(number=pos) for pos in (1, 2))
    path.write_text(f"# Task plan\n\nDesign: {pin}\n{tasks}")
    return path
