<!--
AGENTS.md template from the arch skill. Copy it to the repository root and replace every <placeholder>.
Size budget: at most 8,000 characters, counted as characters with Python len(text), not bytes; about 100 to 200 lines as a guide.
The budget is explained in the arch skill, references/harness.md, section "AGENTS.md size budget".
This file is a map. Details go in docs/; rules for one module go in a nested AGENTS.md in that module.
Default-No: keep a line only if most tasks in this repository need it.
Claude Code reads AGENTS.md directly only from version 2.1.277, and only when no CLAUDE.md exists; otherwise, or on older versions, add the line @AGENTS.md to CLAUDE.md to import this file.
Delete the guidance comments when you fill in the file; agents read them and they count toward the budget.
-->

# Agent instructions: `<project-name>`

## What this system is

`<One or two sentences: what the system does and for whom.>`

- **System kind**: `<game | content pipeline | enterprise service | agent workflow | default baseline>`. For a mixed system, name the primary kind first.
- Triage every change as trivial, lite or full before work starts, using the path and pattern table in `REVIEW.md`.

## Canon map

<!-- Canon is the current source of truth. Point to it; do not copy it here. -->

| Topic | Source of truth |
|---|---|
| Architecture, non-goals and invariants | `docs/rfcs/<NNN>-<name>.md` |
| API, schema, lock order and event payloads | `docs/<contracts-file>.md` |
| Review rules and risk tiers | `REVIEW.md`, read from the default branch |
| How to drive the app (feature map guide) | `docs/<feature-map-guide>.md` |
| Acceptance criteria (locked) | `<path, for example evals/acceptance/>` |
| Rules for one module | nested `AGENTS.md` in `<module-dir>/` |

## Rules enforced by checks

<!-- List only rules that a check enforces. See the arch skill, references/harness.md, section "Mechanical enforcement". -->

| Rule | Enforced by | Command |
|---|---|---|
| `<for example: request handlers never import the database package>` | `<structural test or lint rule>` | `<command>` |
| `<rule>` | `<check>` | `<command>` |

## Rules not yet enforced

<!-- Judgement calls that no check covers yet. Name a candidate check if one is planned. -->

| Rule | Candidate check |
|---|---|
| `<rule>` | `<planned check, or none>` |

## Write boundaries

<!-- Keep this table in line with the arch skill, references/harness.md, section "Write boundaries for agents". -->

| Boundary | Paths |
|---|---|
| May edit | `<source directories>`, `<docs/ guides>`; the rules in this file, only as a new version that a human reviews as a diff |
| Add-only | New test files matching `<test-file pattern, for example tests/ or *_test.go>`, and new test cases added to an existing test file with no existing line changed or deleted and no test name reused; additions may not change the results of existing tests |
| Forbidden | `evals/` and the locked acceptance criteria; existing tests and assertions; core safety gates and verifiers; test, eval and grader timeouts; `REVIEW.md`; CI configuration; test runner configuration; baselines, snapshot and golden files; guard scripts and hooks; check fixture directories; allowlists and central exception lists; `<project-specific paths>` |

- To change a forbidden path, propose the change and wait for a human.
- The number of collected and executed tests may not drop.
- Agents work in an isolated clone.
- The guard `<guard-script-path>` checks these boundaries in CI, where agents cannot edit it.

## Verification commands

<!-- Cheap checks first. Replace each line with the project's real command. -->

```text
<build command>
<lint and typecheck command>
<structural tests command>
<unit and property tests command>
<integration and concurrency tests command, run against the real database engine>
<E2E tests or verify flow command>
```

Stamp every commit with a RAN stamp: one `RAN: <command> -> <result>` line for each check that ran, and one `NOT RUN: <check> (<reason>)` line for each check that did not. If nothing ran, write `unverified` and the reason.

## Working rules

<!-- These are the arch skill's always-on rules. Add project rules after them. -->

1. Before asking the human to choose between technical options, explain each option in plain language: a concrete failure scenario, its cost now and its cost of changing later. For a real decision (one where the options fail in different ways or cost different amounts to reverse), offer at least two options, recommend one, and let the human decide.
2. Never claim done without evidence: list the checks you ran and their results, or say "unverified".
3. Never skip, delete or quarantine a failing or flaky test, add sleeps to it, or retry it blindly; after 3 failed fix rounds on the same check, stop and hand over what you tried and your root-cause hypotheses.
4. Never edit a check that judges your own change (assertions, evals, verifiers, REVIEW.md, CI config, allowlists) to make it pass; propose the change and wait for a human.
5. A new check counts only after it has been shown to fail on a known-bad version.
6. A finding is a finding: keep every failing check and review finding open until it is fixed or disproved with evidence. Never loosen a check to get a green run (a check that is itself wrong changes only through a human-approved proposal), and never dismiss a review finding without refutation evidence.
7. Never fill in an approver, sign an exception or give an approval on a human's behalf; stop and ask. Exceptions carry four fields: rule, reason, expires, approved-by. See the arch skill, references/harness.md, section "Exceptions need a human signature".
8. Prompts, instruction files and hooks are guardrails, not security boundaries; hard boundaries are permissions the agent does not hold, such as a database role that cannot change the schema.
9. Link every fact or figure taken from an outside source (an article, a paper, documentation) to that source; if you cannot, present it as your own judgement, not as fact.

## Not-Canon

<!-- Records of intent and history. Agents may read them, but they do not describe the current system. -->

- Plans, exploration notes and review drafts live in `<docs/notes/>`, carry a date in the file name (`<YYYY-MM-DD>-<topic>.md`) and are not loaded automatically.
- `signals/` holds friction records and is git-ignored.
- When a section of this file turns into history, move it to a dated file in `<docs/notes/>` and delete it here.
