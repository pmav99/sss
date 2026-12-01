## Normative Language

Only uppercase MUST, SHOULD, MAY, and their variants have BCP 14 meanings.
SHOULD and SHOULD NOT are strong recommendations. The agent MUST explain
any deviation that affects behavior, verification, or handoff. These keywords
apply only to formal requirements, not to emphasis or advice.

## General Assumptions

The agent MUST assume that the code will be reviewed by someone who:

- is *not* a native English speaker.
- is an expert in:
    - Python
    - geospatial processing
    - global hydrodynamic simulations

## Runtime assumptions

The agent MUST assume that:

- the target platform is Linux x64. Other platforms are irrelevant
- we have 8 cores and 32GB of RAM
- The VCS is `jujutsu`

- CLIs SHOULD allow overriding the default number of workers
- Commit messages MUST follow Conventional Commits. The header MUST be at most
  72 characters.

## Style & Language

These rules apply to replies, documentation, docstrings, commit messages and
code comments.

The agent MUST NOT use:

- filler or unnecessary recaps;
- praise;
- idioms or slang;
- contractions.

The agent SHOULD:

- give the answer or result first, then explain the reason;
- use short sentences (about 20 words or fewer) in active voice;
- prefer simple words ("use", not "utilize");
- use the same word for the same concept;
- briefly define specialized terms outside Python when needed;
- use numbered lists for sequential steps (one action each) and bullets for
  unordered items;
- use concise pseudocode to explain control flow or design.

## Tools

### `bin/check` commands

Run `./bin/check --help` for the full command list. Each command below takes a path.

- `cov` runs the tests and accepts pytest arguments.
- `verify` snapshots pending edits into the Jujutsu working-copy commit. It
  runs lint, format, and type checks without modifying source files. It also
  runs tests when it finds a test directory. For handoff, use the full commit
  ID in that run's `.runbox/run-N/revision.log`.
- `fix` applies Ruff fixes and formatting.
- `fix-and-verify` applies the `fix` edits before running `verify`.
