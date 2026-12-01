"""Git and GitHub operations scoped to the checkout's origin."""

import json
import os
import re
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, TypeGuard, cast


class _RepoInfo(TypedDict):
    full_name: str
    html_url: str
    default_branch: str
    id: int


type Environment = Mapping[str, str] | None
type Body = Mapping[str, str | int] | None


def github_fields(entry: object) -> dict[str, object]:
    if not isinstance(entry, dict):
        raise ValueError("Invalid issue or user response from GitHub.")
    return cast(dict[str, object], entry)


def is_integer(field: object) -> TypeGuard[int]:
    return type(field) is int  # noqa: WPS516 -- JSON booleans are not integers.


def positive_id(number: object) -> int:
    if not is_integer(number) or number < 1:
        raise ValueError("Expected a positive GitHub ID or issue number.")
    return number


def git(*args: str, stdin: bytes | None = None, env: Environment = None) -> bytes:
    """Run Git without converting blob contents or altering the checkout."""
    command = ["git", *args]
    reply = subprocess.run(command, input=stdin, capture_output=True, env=env, check=False)
    if reply.returncode:
        raise RuntimeError(reply.stderr.decode(errors="replace").strip() or "Git command failed.")
    return reply.stdout


@dataclass(frozen=True)
class Repository:
    origin: str
    name: str
    root: str
    default: str
    identity: int

    @classmethod
    def current(cls) -> Repository:
        origin = git("remote", "get-url", "origin").decode().strip()
        match = re.fullmatch(
            r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+)", origin
        )
        if not match:
            raise ValueError("Expected a GitHub origin.")
        name = match[1].removesuffix(".git")
        repo = cast(_RepoInfo, request(f"repos/{name}"))
        return cls(origin, repo["full_name"], repo["html_url"], repo["default_branch"], repo["id"])

    def ref(self, ref: str) -> str:
        output = git("ls-remote", "--refs", self.origin, ref).decode().splitlines()
        if not output:
            return ""
        sha, actual = output[0].split("\t")
        if len(output) != 1 or actual != ref or not re.fullmatch("[0-9a-f]{40}", sha):
            raise RuntimeError(f"Unexpected remote response for {ref}.")
        git("fetch", "--no-tags", "--no-write-fetch-head", self.origin, sha)
        return sha

    def tip(self) -> str:
        sha = self.ref(f"refs/heads/{self.default}")
        if not sha:
            raise ValueError("Remote default branch is missing.")
        return sha

    def push(self, ref: str, old: str, new: str) -> None:
        git("push", f"--force-with-lease={ref}:{old}", self.origin, f"{new}:{ref}")

    def api(self, path: str, *, pages: bool = False, body: Body = None, method: str = "GET") -> object:
        return request(f"repos/{self.name}/{path}", pages=pages, body=body, method=method)


def request(endpoint: str, *, pages: bool = False, body: Body = None, method: str = "GET") -> object:
    args = [
        "gh",
        "api",
        "--hostname",
        "github.com",
        "-H",
        "X-GitHub-Api-Version: 2022-11-28",
        "-X",
        method,
        endpoint,
    ]
    if pages:
        args.extend(("--paginate", "--slurp"))
    stdin = ""
    if body is not None:
        args.extend(("--input", "-"))
        stdin = json.dumps(dict(body))
    reply = subprocess.run(
        args,
        input=stdin,
        text=True,
        capture_output=True,
        check=False,
    )
    if reply.returncode:
        raise RuntimeError(reply.stderr.strip() or f"GitHub request failed: {endpoint}")
    payload = cast(object, json.loads(reply.stdout))
    if not pages:
        return payload
    if not isinstance(payload, list) or not payload:
        raise RuntimeError(f"Incomplete paginated response: {endpoint}")
    if not all(isinstance(page, list) for page in cast(list[object], payload)):
        raise RuntimeError(f"Invalid page: {endpoint}")
    return [entry for page in cast(list[list[object]], payload) for entry in page]


DESIGN_PATH = re.compile(r"epics/([a-z0-9]+(?:-[a-z0-9]+)*)\.md")


def slug_for(path: str) -> str:
    match = DESIGN_PATH.fullmatch(path)
    if not match:
        raise ValueError("Use the exact path epics/<lowercase-hyphenated-slug>.md.")
    return match[1]


def check_root() -> None:
    root = Path(os.fsdecode(git("rev-parse", "--show-toplevel")).rstrip("\n"))
    if Path.cwd() != root:
        raise ValueError("Run epic commands from the repository root.")
