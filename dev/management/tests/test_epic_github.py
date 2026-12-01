import json
from hashlib import sha256
from subprocess import CompletedProcess
from unittest.mock import patch

import pytest
from management._epic_github import Repository, check_root, request
from management._epic_parent import Record

from tests.conftest import DESIGN, Service

_TASKS = "tasks"


def test_read_all_pages_and_send_request_body() -> None:
    reply = CompletedProcess(["gh"], 0, "[[1], [2]]", "")
    with patch("management._epic_github.subprocess.run", return_value=reply) as run:
        assert request("test", pages=True) == [1, 2]
        assert "--paginate" in run.call_args.args[0]
        assert request("test", method="POST", body={"title": "design"}) == [[1], [2]]
        assert run.call_args.kwargs["input"] == json.dumps({"title": "design"})


@pytest.mark.parametrize(
    ("status", "payload", "message"),
    [(1, "", "forbidden"), (0, "[]", "Incomplete"), (0, "[null]", "Invalid page")],
)
def test_api_errors_stop(status: int, payload: str, message: str) -> None:
    reply = CompletedProcess(["gh"], status, payload, "forbidden")
    with (
        patch("management._epic_github.subprocess.run", return_value=reply),
        pytest.raises(RuntimeError, match=message),
    ):
        request("test", pages=True)


def test_repository_uses_checkout_origin() -> None:
    metadata = {
        "full_name": "acme/demo",
        "html_url": "https://github.com/acme/demo",
        "default_branch": "trunk",
        "id": 3,
    }
    with (
        patch("management._epic_github.git", return_value=b"git@github.com:acme/demo.git\n"),
        patch("management._epic_github.request", return_value=metadata) as api,
    ):
        repo = Repository.current()
        api.assert_called_once_with("repos/acme/demo")
        assert repo.name == "acme/demo"
        assert repo.default == "trunk"
    with (
        patch("management._epic_github.git", return_value=b"not-github"),
        pytest.raises(ValueError, match="GitHub origin"),
    ):
        Repository.current()


def test_remote_errors_fail_closed(service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    with (
        patch("management._epic_github.git", return_value=b"bad\trefs/heads/main\n"),
        pytest.raises(RuntimeError, match="Unexpected remote"),
    ):
        service.repo.tip()
    with patch.object(Repository, "ref", return_value=""), pytest.raises(ValueError, match="missing"):
        service.repo.tip()
    monkeypatch.chdir(".git")
    with pytest.raises(RuntimeError):
        check_root()


@pytest.mark.parametrize(
    ("field", "bad", "message"),
    [
        ("key", "other", "design key"),
        ("creator", "1", "numbers"),
        ("sha", "bad", "pin"),
        (_TASKS, False, "Invalid apply record"),
        (_TASKS, {"digest": "bad"}, "Invalid apply plan digest"),
        (
            _TASKS,
            {"digest": sha256(b"plan").hexdigest(), "count": -1, "actor": 8},
            "Invalid apply task progress",
        ),
        (_TASKS, {"digest": sha256(b"plan").hexdigest(), "count": 0, "actor": 8}, "Invalid parent record"),
        ("repinning", "0123456789abcdef0123456789abcdef01234567", "Unfinished legacy pin change"),
    ],
)
def test_unsafe_parent_record_fails_closed(field: str, bad: object, message: str) -> None:
    record: dict[str, object] = {
        "key": DESIGN,
        "sha": "0123456789abcdef0123456789abcdef01234567",
        "creator": 7,
        "nonce": "request-id",
        "number": 0,
        "repinning": "",
    }
    record[field] = bad
    with (
        patch("management._epic_parent.git", return_value=json.dumps(record).encode()),
        pytest.raises(ValueError, match=message),
    ):
        Record.read("head", DESIGN)
