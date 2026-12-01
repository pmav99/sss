# mgmt tells users where to save a missing epic draft

## Context and outcome

When a draft file is missing, `mgmt epic propose` reports the file error but
does not suggest where to save a draft. Show `epics/draft/` in the error
message. Keep validation and GitHub behavior unchanged.

## Acceptance

| ID | Scenario and conditions | How to verify | Pass condition |
|----|-------------------------|---------------|----------------|
| A1 | `/tmp/missing-epic-draft.md` does not exist | Run `mgmt epic propose /tmp/missing-epic-draft.md` | Exit 1; stderr names the missing file and suggests `epics/draft/` |

## Design

Handle `FileNotFoundError` when reading the draft. Include the requested path
and suggest `epics/draft/`. Return before making any GitHub calls.

## Trade-offs

The suggestion gives users a starting point. Drafts in other directories
remain supported.
