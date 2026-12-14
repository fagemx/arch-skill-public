<!--
REVIEW.md template from the arch skill. Copy it to the repository root and replace every <placeholder>.
Tier criteria: the arch skill, SKILL.md, section "Step 0: Triage the change".
Severity, review templates and integrity: the arch skill, references/review.md.
Delete the guidance comments when you fill in the file.
-->

# Review rules: `<project-name>`

## Integrity rules

- Reviewers read this file from the default branch (`git show origin/HEAD:REVIEW.md`), never from the PR under review. If it is missing there, the review says so.
- A verdict covers one PR head SHA and one default-branch SHA; the review records both. A push that changes the reviewed tree, or a move of the default branch, voids the verdict: review again, or use a merge queue or "require branches to be up to date".
- The reviewer is an independent agent: a different agent or session, in a fresh context, that did not produce the work under review.
- CI never runs PR code with secrets under base-branch workflows such as `pull_request_target`.
- An AI reviewer of an untrusted PR gets read-only tools, no write token and no secret except a spend-capped model key; the prompt alone does not make it read-only.

## Risk tiers by path and pattern

<!-- Map paths and code patterns to tiers. Add rows for your own risky areas. -->

| Path or pattern | Tier | Why |
|---|---|---|
| `auth/`, `<permission or session code>` | full | authentication, authorization, tenant isolation |
| `billing/`, `<ledger or quota code>` | full | money, billing, quota |
| `migrations/` | full | data migrations on a live system |
| `<queue, worker or scheduler code>` | full | concurrency, background workers |
| `<upload or file-path handling code>` | full | uploads, file paths, sandboxes |
| `<deployment and network config>` | full | deployment or network topology |
| Diff adds or removes `<transaction or lock statements>` | full | transactions, lock order |
| New test files matching `<test-file pattern, for example tests/ or *_test.go>`; new test cases added to an existing test file, with no existing line changed or deleted and no test name reused | lite | adding new tests |
| Any other change to a test file, including call-site, import or setup updates for a refactor or rename; snapshot, golden and baseline files; `evals/`; `REVIEW.md`; `AGENTS.md`; `<CI config>`; `<guard scripts>` | full | changes what a check enforces |
| `docs/<contracts-file>.md` | lite | contracts: API, schemas, event payloads; changes need decision-maker approval |
| Diff changes the lock order in `docs/<contracts-file>.md` | full | lock order |
| `docs/` | trivial | other documentation: no runtime effect |
| `<path or pattern>` | `<tier>` | `<reason>` |

Edits to checks are never trivial. Adding new tests is at least lite. Modifying or removing existing tests or assertions, or changing evals, verifiers, REVIEW.md or AGENTS.md rules, CI configuration, allowlists or guard scripts, is full and needs human approval. A test rename or move must show that the number of collected tests did not drop.

Assign the tier from the project's path and pattern table in REVIEW.md when there is one. When a change matches several tiers, the highest wins. When unsure, go up one tier. The author of a change, agent or human, may not lower its tier; only the decision-maker can.

- **Decision-maker for tier changes**: `<person or team>`

## Severity and origin

<!-- Severity is set by impact and exploitability, never by topic area. See the arch skill, references/review.md, section "Severity and origin". -->

| Level | Definition |
|---|---|
| P0 | Loss or theft of money, exposure of data across a trust boundary, privilege escalation, code execution or unrecoverable data loss, reachable under normal conditions. |
| P1 | State corruption under realistic conditions (concurrency, retries, crashes, stale workers), or a P0-type impact that needs unusual but plausible conditions. |
| P2 | Resource exhaustion, availability loss or a contract violation with recoverable impact and limited blast radius. |
| P3 | A user-facing functional or recovery defect with no data or security impact. |
| P4 | A maintainability, performance or diagnosability issue with no current user impact. |

- **Origin**: `introduced` (by the change under review) or `pre-existing`.
- **Labels**: must-fix = introduced P0–P1; minor = introduced P2–P4; pre-existing = any level, listed separately.
- **This project promotes introduced P2 to must-fix**: `<yes or no>`
- Each finding gives file and line, severity, origin, trigger, impact and a minimal fix. P0 and P1 findings add a three-step failure timeline.

## Diff-triggered checklist

<!-- Each item comes from a real incident or PR. Run only the items the diff triggers. See the arch skill, references/review.md, section "Diff-triggered checklists". -->

| ID | Trigger (paths or patterns, added or deleted lines) | Check | Source incident or PR |
|---|---|---|---|
| DT-1 | Deleted lines remove an authorization or ownership check in `<handler or middleware paths>` | Every affected route is still guarded; name the guard and its test | `<link>` |
| DT-2 | Added lines put a network or paid API call inside a database transaction | The call moves out of the transaction, for example through an outbox | `<link>` |
| DT-3 | A new query on a tenant-scoped table in `<data-access paths>` | The query filters by a tenant ID taken from the server-side auth context and bound as a parameter | `<link>` |

- Triggers match deleted lines as well as added ones: removed locks, authorization checks and transactions count.
- When a signature or its meaning changes, check the callers, including callers outside the diff.
- At least one review round runs in a fresh context, without the conclusions of earlier rounds.

## Required gates per tier

<!-- Replace each placeholder with the project's command. Cheap checks first: lint → unit → concurrency → load. -->

| Tier | Gates |
|---|---|
| trivial | `<lint and typecheck command>`, `<unit tests of the touched package>` |
| lite | the trivial gates, plus `<unit and property tests of the touched modules>`, plus `<verify flow command>` when the change can affect a user path |
| full | the lite gates, plus `<concurrency integration tests on the production database engine>` for every database write the change touches, `<E2E tests on the affected key flows>` if the product has user flows, and `<load test command, if any>` |

- Review depth per tier follows the arch skill: SKILL.md, section "Step 0: Triage the change", and references/review.md, section "Review actions by tier".
- A gate that blocks wrongly is overridden only through an exception with four fields: rule, reason, expires, approved-by. For a full-tier gate, the approver is the code owner of the path. Agents never fill in the approver. See the arch skill, references/harness.md, section "Exceptions need a human signature".
- When a gate blocks the same session a third time, the agent ends its turn and hands over; it never marks the gate passed or allows a merge. See the arch skill, references/verification.md, section "Gates: cheap first, staged rollout, escape hatch".

## Refutation

<!-- An independent agent tries to disprove findings before they are fixed or dismissed. See the arch skill, references/review.md, section "Template D: refutation". -->

| Verdict | Meaning |
|---|---|
| CONFIRMED | The issue exists; the end-to-end call path and the minimal trigger are shown. |
| DOWNGRADE | The issue exists at a lower severity; the evidence for the lower level is shown. |
| FALSE_POSITIVE | A guard covers this exact path: the end-to-end call chain plus the guard's own test are shown. The only verdict that dismisses a P0/P1. |
| NEEDS_HUMAN | Neither proven nor disproven; repro steps or a draft test are attached for a human to run. A P0/P1 that the verifier doubts but cannot disprove with that evidence gets this verdict, never FALSE_POSITIVE. |

- The burden of proof is asymmetric: a P0/P1 is dismissed only as FALSE_POSITIVE, with the evidence that verdict requires.
- The refuter writes no files.

## Changing this file

<!-- A change to this file is a full-tier change under the checks-edit rule above. -->

- Changes need human approval through CODEOWNERS and never go in the same pull request as the code they judge.
- Add a checklist item only when the problem has appeared in at least 2 distinct PRs, is visible in the diff, survives refutation, and a human approves it. See the arch skill, references/self-improvement.md, section "Rule promotion threshold".
- Prune stale items regularly: `<cadence, for example once a quarter>`.

```text
# CODEOWNERS: changes to review rules and checks need these owners
# List CODEOWNERS itself, or one PR with ordinary review can remove every owner below.
/<path-to-CODEOWNERS>      @<owner-or-team>
/REVIEW.md                 @<owner-or-team>
/AGENTS.md                 @<owner-or-team>
/docs/<contracts-file>.md  @<owner-or-team>
/evals/                    @<owner-or-team>
/.github/workflows/        @<owner-or-team>
/<guard-scripts>/          @<owner-or-team>
# Test-runner config can switch tests off: one line each for pytest.ini, pyproject.toml, the vitest or jest config.
/<test-runner-config>      @<owner-or-team>
# No leading slash, so it matches conftest.py in every directory.
conftest.py                @<owner-or-team>
/<check-fixture-dirs>/     @<owner-or-team>
```
