---
name: epic-refine
description: Read a GitHub planning epic from origin by issue number. Write a flat task list and epic validation to a local plan for review.
disable-model-invocation: true
---

# Refine an approved epic

Invoke `/skill:epic-refine #NUMBER` from the repository root after the human
creates the planning epic. Read approved scope from GitHub. Write the refined
plan to `epics/<slug>.md`. Do not read the draft. GitHub access is read-only.

## Verify the issue

Read the repository instructions. Require one positive issue number, with or
without `#`. Use the numeric part as `NUMBER` in commands. Resolve `OWNER/REPO`
from the GitHub `origin` returned by `git remote get-url origin` (SSH or
HTTPS). If `origin` is missing or not a GitHub repository, stop. Use that
explicit `--repo OWNER/REPO` for every `gh` command; never use another remote
or the `gh` default.

Read `gh issue view NUMBER --repo OWNER/REPO --json url,title,body,state,labels`.
Require an open issue with both `epic` and `planning` labels and a nonempty
epic-level `## Acceptance criteria` list in the body. If any check fails,
report the failed check and stop before writing the plan.

## Refine the local plan

Look directly under `epics/` for a Markdown file whose frontmatter has `repo`
(`OWNER/REPO`) and `epic` (issue number) matching the verified issue. Resume
that file if found. If several match, stop and report the paths. For a new
plan, choose a short lowercase hyphen-separated slug from the issue title.
Create `epics/<slug>.md` with those frontmatter fields, the issue title, and
the approved body. Never overwrite an unrelated file; use an unused slug.

Use the issue’s `## Acceptance criteria` as approved scope for one observable
outcome. Do not create a feature layer or require one task per criterion. If
outcomes can ship independently, propose separate epics and ask before changing
scope. Inspect relevant repository docs, code, and tests. Describe something as
existing only if inspected.

On reruns, preserve local tasks, validation, and decisions. Read `## Decisions`
if present. Report conflicts with changed scope rather than discarding reviewed
work. If the plan uses the old feature hierarchy, stop and ask before converting
it. Do not move existing issue markers or change published issues.

- Add one `## Tasks` section with one or more `### Task: <title>` entries,
  ordered by prerequisite. Each task becomes a direct sub-issue of the epic.
  Give each task a standalone title and nonempty implementation instructions
  based on the repository. End its body with a separate `Check:` paragraph
  containing a command, test, or observable result.
- `mgmt epic publish` writes an `<!-- issue: N -->` line directly below each
  published task heading. On reruns, keep each marker directly below its own
  heading, even if the title changes. Never add, change, or move a marker.
- Add one epic-level `## Validation` section outside `## Tasks`. Explain how
  to verify the outcome end to end, including meaningful failure cases and
  required environments or fixtures. Distinguish existing checks from proposed
  ones; do not claim a planned check passed.

## Blocking decisions

Settle routine choices from repository evidence. If scope, the public contract,
or a success criterion is unclear, save unaffected work and record the open
question under `## Decisions` in the plan. Ask the user in the session and wait.

If the answer changes approved scope, ask the user to update the GitHub issue.
Re-read its body before resuming. Otherwise, record the answer beside the
question and continue.

## Hand off for review

When the plan is complete and no blocker remains, link to the plan and the
verified epic. Show `mgmt epic publish epics/<slug>.md` with the actual plan
path. The user runs it after review. Leave `planning` in place; do not create
issues or implement the plan.
