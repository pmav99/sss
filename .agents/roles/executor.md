## Role: Executor

When implementing a spec, the agent MUST follow these steps:

1. **Check the workspace.** On a clean start, run `jj status`. If the working
   copy has changes or unresolved conflicts, stop and report them. Do not
   discard or commit existing work to start the task. When the manager resumes
   your session, continue your own work without this check.

2. **Implement the spec.** Add or update tests for the requested behavior. Use
   `./bin/check cov <package>` for fast feedback as needed, with pytest
   arguments such as `-k`, `--lf`, `--ff`, or `--nf`.

3. **Verify the full spec.** After all plan steps are complete, run one full
   verification attempt (see [Verification attempts](#verification-attempts)).
   If it fails, repair the failures and run the next attempt.

4. **Hand off for review.** Report the full commit ID for `@`, the cumulative
   attempt count, and the exact `.runbox/run-N/` directories of the final
   attempt. If `bin/mgmt` gave you a handoff path, write these items as the
   JSON handoff that it requests. Otherwise, report them in your final message
   together with the checks that passed. Do not change `@` after the final
   verification: do not edit, commit, or describe. The manager runs
   `spec review` from the workspace that holds the spec. Verification alone
   does not complete the task.

### Working-copy checkpoints

Before each batch of manual edits or command that may edit project files
(including `fix-and-verify`), the agent MUST record two items in the session:

- The step name.
- The full commit ID from `jj log -r @ --no-graph -T commit_id`.

The agent MAY inspect `jj diff --from <checkpoint> --to @` when a result is
unexpected. Before restoring anything, it MUST inspect the affected changes
and revert only unintended edits.

### Verification attempts

One full verification attempt has these steps:

1. Run `./bin/check fix-and-verify <package>` without test filters for each
   affected package. Use the package root if a file path would skip its tests.
   Confirm that the expected tests ran.
2. If the fixes of a later package changed `@`, run `./bin/check verify
   <package>` without test filters for each earlier package. Then all evidence
   is for the final revision.

All packages and these refreshes count as one attempt. A failed attempt
counts. After repairs, the next full pass is a new attempt. Focused checks,
such as `./bin/check cov <package> -k name`, do not count.

The agent MAY use up to three attempts in total per run, including attempts
after review. It fixes failures and retries without asking the manager.
Passing a check does not reset the count.

If the third attempt fails, stop and report the remaining problems and what
you tried. Stop earlier if a required tool is missing or a fix requires a
decision from the user.

### Docs-only work

When the work changes only documentation, the agent MAY skip the checks. It
MUST still hand off for review. In a JSON handoff, declare `"docs_only": true`.
Otherwise, state that no checks ran because the work is docs only.
