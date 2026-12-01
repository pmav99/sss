# Serial epic workflow

One epic delivers one outcome through two pull requests. The **design PR**
defines the outcome and its Acceptance criteria. Merging it approves the
design. The **implementation PR** delivers the changes. It can merge only
when every Acceptance criterion passes on its final revision.

Proposed workflow:

1. **Draft the design.** Use `epic-design` and review the local draft.
2. **Approve the design.** Run `mgmt epic propose epics/draft/<slug>.md`, then
   review and merge the design PR in GitHub.
3. **Plan the work.** Use `epic-plan` on the approved design revision. Review
   `plan.md`. If the design changes before apply, update and review the plan.
4. **Start the epic.** Run `mgmt epic apply plan.md`. It creates the parent
   issue, pins the design revision from the plan, creates the tasks and epic
   branch, and prints the parent issue number.
5. **Integrate tasks.** Run `mgmt epic run-next 1234` once per task. Replace
   `1234` with the number printed by `apply`.
6. **Verify and merge.** Check every Acceptance item on the final implementation
   PR revision. If all checks pass, merge in GitHub with **Create a merge commit**.
7. **Close the epic.** Run `mgmt epic close 1234` to verify delivery and close
   the parent issue.

## Repository prerequisites

- Enable merge commits in GitHub. Use the normal merge path for design and
  ordinary PRs. Merge epic PRs manually after the
  [final gate check](#manual-merge); do not use auto-merge for them.
- Reserve `epic/*` branches, `epic-pin/*` tags, and `epic-registration/*`
  branches for workflow commands. Commands refuse to force-push or delete an
  active epic branch, or replace or delete a pin tag.
- Verified in `pmav99/sss` with GitHub REST API version `2022-11-28`: two
  sub-issues created with `parent_issue_id` set to the parent’s database ID in
  each create request appeared exactly once in creation order when listing
  direct sub-issues. Repeat this check if the repository, credentials, or API
  version changes. If atomic creation or ordered listing is unavailable, stop;
  create-then-link is not a v1 fallback.

## 1. Draft the design

Use `epic-design` and the [one-page template](#design-document-template) to
write `epics/draft/<slug>.md`. Review the outcome and Acceptance table locally.

## 2. Approve the design

From the repository root, run `mgmt epic propose epics/draft/<slug>.md` to
open a design PR for `epics/<slug>.md`. Review and merge the PR in GitHub.
The merge approves the design; it does not create an issue or start work.

## 3. Plan the work

Give `epic-plan` the permalink to `epics/<slug>.md` at the approved revision
on the remote default branch. The skill reads that design and relevant code
and tests. It writes a local `plan.md` with the exact design permalink,
including its SHA, and each ordered task’s title, scope, risks, and named
tests. Review the plan before starting the epic. If a design amendment
merges before `apply`, update the permalink and affected tasks, then review
`plan.md` again. Planning creates no issues and dispatches no work.

## 4. Start the epic

Throughout the workflow, **read all pages of direct sub-issues in GitHub
order**. Reject cross-repository tasks rather than filtering them out: `Task:
#42` must identify exactly one issue in this repository.

Run `mgmt epic apply plan.md` from the repository root, without concurrent task edits:

1. Validate the nonempty plan and its design permalink before creating issues.
   Require the revision in the remote default branch’s history. Before the
   first parent creation request, compare that design with the current file at
   the same path. If it changed, stop for a plan update.
2. Create the parent issue with the plan’s design permalink as its pin, or
   recover the same parent on retry (see [parent creation](#parent-creation)).
   The examples use `1234` for its issue number.
3. Require existing task keys to match a prefix of the plan. Each key is
   `(SHA-256 of exact plan file, one-based task position)`.
   Create the missing suffix in order, one confirmed request at a time, with
   key and parent set at creation. Reread the whole queue even if nothing was
   created. Require an exact match; on a discrepancy or incomplete read, stop
   without deleting or reordering issues.
4. Create an annotated tag `epic-pin/1234` at the SHA in the parent’s
   design permalink with the file path in its annotation; reuse only an exact
   match. Then create `epic/1234` at that SHA. **Branch creation is the
   handoff.** Print the parent issue number. Check the parent permalink
   against the tag before dispatch, at the gate, and at close.

After an interruption, rerun `apply` with the unchanged plan. Before handoff,
`apply` reserves each task key before sending its create request.
A rerun confirms a reserved task only if the direct queue shows the expected
key and creator. If the task is not visible, stop: an empty read cannot prove
the create failed. Do not retry the create manually or edit the reservation
record. If the branch already exists, confirm the handoff or report the
unexpected branch. Never reset it or replay the plan.

After handoff, edit pending tasks in GitHub, not `plan.md`. To drop an
unintegrated task, note why on the parent and detach it. **Never detach
integrated work.** After integration, changed requirements or review fixes get
a new sub-issue; reopen the old task only to repair its record.

## 5. Integrate tasks

A task is **complete at head `H`** if its sub-issue is closed as *completed*,
its review and named tests passed on its recorded integrated SHA, and that
commit lies on the first-parent path from `H` back to the pin, excluding the
pin. It must carry exactly one `Task: #<sub-issue>` and one `Design: <pinned
permalink>` trailer, both matching the record.

`mgmt epic run-next 1234` holds one run per epic through push and bookkeeping.
Do not edit the queue or sync the branch during a run or its reconciliation.

1. **Select.** Stop if the linked implementation PR is closed or merged. Fetch
   the epic head (the *dispatch SHA*) and walk the queue, skipping only tasks
   complete at that SHA. Stop on a blocked or improperly closed task; do not skip
   it. If none remain, report that.
2. **Check for an earlier push.** If the selected task’s trailer already appears
   on that first-parent path, reconcile the push instead of starting work again.
3. **Prepare the task spec.** Fetch the task’s title, scope, risks, named tests,
   relevant comments (including prior rejections), and pinned design from GitHub
   before calling `agora refine`. Pass the fetched text and any relevant code
   from the dispatch SHA as context. Agora drafts the spec, has a separate agent
   review it, and revises it. Save the result as `task-spec.md` and post it as a
   comment on the GitHub sub-issue before implementation. Leave the issue body
   unchanged.
4. **Implement.** Give an isolated worker the dispatch SHA and the published
   spec. The worker returns a candidate; it cannot push the branch.
5. **Review and test.** An agent separate from the worker reviews the candidate
   diff against the published spec. `run-next` runs the named tests on the
   candidate SHA. Require the dispatch SHA as sole parent (except for conflict
   resolution below), matching trailers, and no task-authored design edits. On
   rejection, comment the reason and SHA, label the task `blocked`, and leave the
   branch unchanged. Unblock explicitly before retrying.
6. **Integrate and record.** Save passing evidence on the task **before**
   pushing that exact SHA without force. If the dispatch head moved, stop. Open or
   reuse one implementation PR from this repository’s `epic/1234` to the intended
   target, initially in draft. Link it from the parent without an automatic
   closing keyword; never silently replace a closed PR. Record the integrated SHA,
   then close the task as *completed*.

On interruption, report the candidate SHA and inspect the remote. If the SHA
landed, verify trailers and saved evidence before repairing bookkeeping.
Otherwise leave the task open. Passing tests do not prove a push landed.

**Target sync:** between runs, a clean sync needs no task. Use a two-parent
merge of `(epic head, fetched target tip)`, without a `Task:` trailer or added
edits. To verify it, check that the second parent is on the target’s
first-parent history and the tree equals the clean automatic merge of the
parents. On conflict, abort and make resolution the next task. For that task
only, accept a candidate with parents `(dispatch SHA, recorded target SHA)`;
review against both parents and apply the usual tests, trailers, evidence, and
closure rules.

## 6. Verify and merge

- **Resolve by actual PR head**, not CI’s temporary test-merge SHA. Read all
  open PRs to the target sharing that head. If none remain, do nothing; if all
  are ordinary, pass. If any is an epic PR, apply the epic rule regardless of
  which PR triggered evaluation. Fail closed on ambiguous ownership, invalid
  branch or parent linkage, or incomplete reads.
- **Check task coverage both ways.** Every attached task must be complete at
  the head. Walking first parents back to the pin, every commit must be the
  recorded SHA of exactly one such task or a verified clean target sync. This
  catches integrated code whose issue was mistakenly detached.
- **Check every Acceptance row in the pinned design.** Read the latest
  `acceptance/<ID>` status for each row on that head. It must be `success`
  from the designated gate identity with a link to the row’s passing evidence.
  Do not use GitHub’s combined status as item evidence. Only the gate publishes
  `acceptance`; give its CI job a different name. Report `pending` for
  outstanding work and non-success with a reason for failed or invalid checks.

Use the same per-head lock for gate evaluations and changes that affect the
result: opening or linking an epic PR, changing task membership
or completion records, and posting results for any Acceptance row. When changing
an open epic PR's head, take both head locks in SHA order. Do not edit these
records outside the coordinated paths. Once the epic PR exists, confirm it is
still open before any such update. Return it to draft before changing its
queue. Refresh the gate after these changes, on head changes, and after
automated or manual results, including failures.

CI or a designated reviewer checks the actual PR head using the row’s
`How to verify` procedure. The gate identity verifies the source of the
evidence and that its SHA matches the head, then posts the result with an
evidence link through the locked update path. For example, for a passing `A1`
result, with `$SHA` set to the checked PR head:

```sh
gh api "repos/$OWNER/$REPO/statuses/$SHA" \
  -f state=success -f context=acceptance/A1 \
  -f description="$RESULT" -f target_url="$EVIDENCE_URL"
```

Report failures as failures. Before rerunning an item on the same head,
return the PR to draft, post `pending` for the item, and refresh the gate to
non-success. Post the result and refresh again. A new head needs new evidence
for every row. Request combined review only after task coverage passes and a
fresh epic evaluation has run; acceptance items may still be pending.

### Manual merge

The designated maintainer coordinates a pause on changes to the epic head,
task records, and Acceptance evidence until merge. Confirm the PR is open
and ready. Require a fresh `success` gate result, approval, and all required
CI checks on the actual PR head. Confirm the current target tip is in that
head’s history. If any check fails or cannot be verified, do not merge.

In GitHub, select **Create a merge commit**. If the head, target tip, or gate
inputs change before merge, stop and repeat the checks. V1 defers the guarded
merge command and its locks. The final check and merge are not atomic:
`close` can detect an invalid delivery but cannot prevent the merge.

After merge, keep task membership and completion records frozen through
closure. Never edit the queue after merge, even if the gate was bypassed:
`close` reads the task records, not a historical snapshot.

## 7. Close the epic

`mgmt epic close 1234` verifies the delivery record; it does not run
Acceptance checks. Verify all three conditions:

1. The linked PR from this repository’s epic branch merged into the intended
   target. The merge has two parents; its second parent is the recorded final PR
   head and has the same tree as the merge.
2. Task coverage passes in both directions at that final head under the frozen
   pin. Use the merge’s first parent as the target tip when verifying clean syncs.
3. For every Acceptance row in the pin, verify the latest `acceptance/<ID>`
   status on the final PR head **as of merge time**. It must have been `success`
   from the designated gate identity with a link to passing evidence for that
   row and head. If the history cannot establish which status was current at
   merge time, leave the parent open and report the ambiguity. Do not use the
   aggregate gate status or later results as substitutes.

On success, record the merge SHA and close the parent as *completed*. On an
incomplete read, report what could not be read and leave the parent open;
retrying `close` rereads the record without changing the evidence cutoff.
If a requirement was missed or pre-merge evidence cannot be verified, record
the miss and leave the parent open. Link any follow-up or revert. Closing as
*not planned* is not verified delivery.

## Design path and parent issue

**Proposal.** Derive `<slug>` from the draft filename without `.md`. Require
lowercase letters and digits with single hyphens between words; reject rather
than rewrite invalid names. Keep `epics/<slug>.md` flat and fixed. Reject a
path on the default branch, claimed by an open PR, or reserved by a pending or
confirmed parent creation. Never overwrite `epic-design/<slug>`. After interruption,
inspect the remote branch and PR; reuse a confirmed matching PR. Leave the draft
unchanged. Add no parent field to the design. Design PRs do not trigger
implementation checks unless an implementation PR shares the head (see
[Verify and merge](#6-verify-and-merge)).

### Parent creation

`apply` uses the checkout’s GitHub `origin`, Git author identity, and
authenticated `gh` account. Accept only the case-sensitive path
`epics/<slug>.md` in the plan’s permalink to this repository. Read the
approved file from the remote revision, not the working copy. Use the same
Acceptance table validator at proposal, apply, gate, and close.

1. Serialize parent creation by repository identity and canonical design path.
   Keep a shared, durable record across restarts. Reconcile pending creates
   first. For a confirmed key, reuse the parent only if its pin matches the
   plan. Stop on incomplete lookup or inconsistent records; issue search
   cannot establish that a key is free.
2. For a new key, record the key and validated plan SHA before requesting
   issue creation. Use the outcome title. Include the key, the plan’s
   `…/blob/<SHA>/epics/<slug>.md` permalink, and that URL with `#acceptance`
   in the initial issue body. Record the confirmed number before creating tasks.
3. On uncertain creation, keep the key blocked. Recover the number and pin
   from the issue service only after verifying creator, key, and permalinks.
   Retry only with proof the request did not and cannot still create an issue.
   A timeout or empty search is not proof. Report unresolved uncertainty
   without issuing another create.

## Design document template

Aim for one page. Before writing, inspect the affected packages, their public
entry points, and nearby tests or scripts. Copy only the block and replace
the prompts. The design goes to review without a parent issue reference.

```markdown
# <Observable outcome>

## Context and outcome
- Today: <who is affected, current behavior, and a repo path or contract
  showing it>
- Outcome: <what that caller will observe instead>
- In scope: <affected packages and entry points>
- Out of scope: <nearest related behavior that will not change>

## Acceptance

| ID | Scenario and conditions | How to verify | Pass condition |
|----|-------------------------|---------------|----------------|
| A1 | <caller, input, initial state> | <CI job/test and invocation, or manual procedure> | <observable result or threshold> |

## Design
<Trace the normal path across the affected packages. State the shared
interfaces, state changes, and failure behavior. Include ordering,
compatibility, rollout, or rollback constraints only where another task or user
depends on them.>

## Trade-offs
<What does this choice cost or leave at risk? If a credible alternative
informed the decision, name it and say why it lost.>
```

**Table contract.** Keep the exact `## Acceptance` heading and one nonempty
table with the four headers shown. Every row is required; empty cells are
invalid. Use unique IDs `A1`, `A2`, …; append rather than renumber during
planning. Keep cells on one line; put shell pipelines in a named script
rather than writing `|` in a cell.

**Example only — do not copy into the design.**

- “Refactor package lookup” names work, not an outcome.
- “Resolver unit tests pass” can be true while the CLI still reports the wrong
  exit code.
- “Handle missing packages gracefully” leaves the verdict to the reviewer.

| ID | Scenario and conditions | How to verify | Pass condition |
|----|-------------------------|---------------|----------------|
| A1 | CLI workspace has no `demo` package; `dist/` is empty | `cli-contract` job, `unknown-package` case: run `tool build demo` from the fixture root | Exit 2; stderr names `demo`; `dist/` stays empty |

**Before `propose`:**
- Name the draft `<slug>.md` using a stable, unused slug. No issue number is
  needed.
- Give every outcome claim a pass/fail verdict through the entry point its
  caller uses. For CI, name the existing or planned job/test that produces the
  item result. For performance, give the baseline, workload, rerun command,
  target, and tolerance.
- Make every criterion verifiable on the final implementation PR head before
  merge. Observations that require a deployment belong in follow-ups, not in
  the Acceptance table; they cannot substitute for evidence on the head.
- Remove placeholders, task lists, progress notes, and test results. Ask for
  missing facts rather than inventing commands, thresholds, or alternatives.
  The criteria freeze when `apply` pins the design on the parent issue. A failed or unverifiable criterion is a miss, not a reason to
  redefine success.

Stop when two workers can implement compatible behavior and an independent
reviewer can decide pass or miss without asking the author.
