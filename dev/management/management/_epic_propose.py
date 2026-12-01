"""Propose one design without creating a parent or changing local files."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict, cast

from management._epic_design import validate_design
from management._epic_github import Repository, check_root, git, slug_for
from management._epic_parent import parent_ref


class _Head(TypedDict):
    repo: dict[str, int] | None
    ref: str
    sha: str


class _Pull(TypedDict):
    number: int
    head: _Head
    base: dict[str, str]
    body: str | None
    html_url: str


def _design_commit(tip: str, path: str, document: bytes) -> str:
    with TemporaryDirectory() as directory:
        env = {**os.environ, "GIT_INDEX_FILE": f"{directory}/index"}
        git("read-tree", tip, env=env)
        blob = git("hash-object", "-w", "--stdin", stdin=document).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    return git("commit-tree", tree, "-p", tip, "-m", f"docs: propose {path}").decode().strip()


def _check_branch(head: str, tip: str, path: str, document: bytes) -> None:
    mismatch = f"Existing design branch does not match {path}; refusing to overwrite it."
    parents = git("show", "-s", "--format=%P", head).decode().split()
    if len(parents) == 1:
        try:
            git("merge-base", "--is-ancestor", parents[0], tip)
        except RuntimeError as error:
            raise ValueError(mismatch) from error
        if (
            git("diff", "--name-status", parents[0], head) == f"A\t{path}\n".encode()
            and git("show", f"{head}:{path}") == document
        ):
            return
    raise ValueError(mismatch)


def _check_available(repo: Repository, number: int, path: str) -> None:
    endpoint = f"pulls/{number}"
    details = cast(dict[str, int], repo.api(endpoint))
    response = repo.api(f"{endpoint}/files?per_page=100", pages=True)
    files = cast(list[dict[str, str]], response)
    if len(files) != details["changed_files"]:
        raise ValueError(f"Incomplete changed-file list for PR #{number}.")
    for change in files:
        if path in (change["filename"], change.get("previous_filename")):
            raise ValueError(f"{path} is claimed by PR #{number}.")


def _same_branch(source: _Head, identity: int, branch: str) -> bool:
    owner = source["repo"]
    return owner is not None and owner["id"] == identity and source["ref"] == branch


def _existing_pr(repo: Repository, branch: str, path: str, head: str, body: str) -> str:
    urls: list[str] = []
    response = repo.api("pulls?state=open&per_page=100", pages=True)
    for pr in cast(list[_Pull], response):
        source = pr["head"]
        if not _same_branch(source, repo.identity, branch):
            _check_available(repo, pr["number"], path)
            continue
        actual = (source["sha"], pr["base"]["ref"], pr["body"])
        if actual != (head, repo.default, body):
            raise ValueError(f"Conflicting design PR #{pr['number']}.")
        urls.append(pr["html_url"])
    if len(urls) > 1:
        raise ValueError(f"Multiple PRs claim {path}.")
    return next(iter(urls), "")


def propose_epic(draft: Path) -> str:
    """Open or recover the matching design PR; return its URL."""
    path = f"epics/{draft.name}"
    slug = slug_for(path)
    document = draft.read_bytes()
    title = validate_design(document.decode())
    return _propose(path, slug, document, title)


def _propose(path: str, slug: str, document: bytes, title: str) -> str:
    check_root()
    repo = Repository.current()
    tip = repo.tip()
    branch = f"epic-design/{slug}"
    ref = f"refs/heads/{branch}"
    if git("ls-tree", tip, "--", path) or repo.ref(parent_ref(slug)):
        raise ValueError(f"{path} already exists or is reserved.")
    head = repo.ref(ref)
    if head:
        _check_branch(head, tip, path, document)
    body = f"After merge, use `epic-plan` with the approved permalink to `{path}`."
    url = _existing_pr(repo, branch, path, head, body)
    if url:
        return url
    if not head:
        repo.push(ref, "", _design_commit(tip, path, document))
    opened = repo.api(
        "pulls", method="POST", body={"head": branch, "base": repo.default, "title": title, "body": body}
    )
    return cast(_Pull, opened)["html_url"]
