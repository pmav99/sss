---
name: epic-design
description: Draft a one-page design for the serial epic workflow. Define one observable outcome, its cross-package design, and the Acceptance table for review before mgmt epic propose.
---

# Draft a serial epic design

Use [the design template and Acceptance table contract](references/design-template.md).
This skill ends at local design review, before publication or task planning.

1. **Establish the outcome.** Inspect the affected packages, public entry
   points, and nearby tests or scripts. Ground current behavior in a repository
   path or contract. Identify the caller, what changes for them, and the nearest
   behavior left unchanged. If the request combines independent outcomes, ask
   which one to draft. Ask about missing scope, contract, or evidence facts.
   Resolve blocking questions before saving a draft.

2. **Write the design.** Use the template's outcome title and exact section and table headings. Omit `Parent:`. Trace the normal path through the
   affected packages. State shared interfaces, state changes, and failure
   behavior. Include constraints other tasks or callers depend on and explain
   the cost or risk of the chosen design. Do not add a task list.

3. **Check Acceptance.** Map every outcome claim to a pass/fail check through
   the entry point the caller uses. Give each row a scenario, reproducible
   verification, and observable pass condition. Name the existing or planned
   CI job and test case, or give the manual procedure.
   Require every row to be verifiable on the final implementation PR head before merge.
   Keep deployment-only observations in follow-ups. Keep existing
   IDs when revising; append new IDs. Check the exact table contract and remove
   placeholders, progress notes, and test results. Ask rather than invent
   missing commands, thresholds, or alternatives.

4. **Save for review.** Save one local draft at `epics/draft/<slug>.md`, using
   an unused lowercase, hyphen-separated outcome slug. Revise an existing
   draft only on request or confirmation, without overwriting unrelated edits.
   If `apply` has reserved or pinned the design, stop instead of drafting a
   replacement. Before `apply`, amend the design through a reviewed design PR,
   then update and review any existing plan.
   Stop when two workers can implement compatible behavior and an independent
   reviewer can decide pass or miss without the author. Link the
   draft and show `mgmt epic propose <actual-draft-path>` as the post-review
   command. If it is unavailable, say so. Do not run it, create issues or PRs,
   plan tasks, or edit implementation files.
