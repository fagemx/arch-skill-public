# Review

Sources: [docs/en/sources.md](../../../docs/en/sources.md). Rules without a link are the author's practice.

This file covers how to rate findings, what review runs at each risk tier, how to keep a review honest, and four copy-ready prompt templates:

- **Template A**: red-team review of a design before any code exists. It runs in Build mode, step 4.
- **Template B**: read-only review of a finished change.
- **Template C**: fixes in small batches, from a review report or an RFC.
- **Template D**: refutation. A second agent tries to disprove each P0/P1 candidate.

At the full tier, Review runs B, then D, then C. The tier criteria live only in [step 0 of SKILL.md](../SKILL.md#step-0-triage-the-change).

Run templates A, B and D with an **independent agent**: a different agent or session that did not produce the work under review and starts in a fresh context, without the conversation and reasoning that produced it. Any capable model will do; never hard-code one. A reviewer that shares the author's context also shares the author's assumptions.

**Contents**

- [Severity and origin](#severity-and-origin)
- [Review actions by tier](#review-actions-by-tier)
- [Review integrity](#review-integrity)
- [Diff-triggered checklists](#diff-triggered-checklists)
- [Template A: design red-team review](#template-a-design-red-team-review)
- [Template B: code review](#template-b-code-review)
- [Template C: batched fixes](#template-c-batched-fixes)
- [Template D: refutation](#template-d-refutation)
- [Evaluating the reviewer](#evaluating-the-reviewer)

## Severity and origin

Every finding gets one severity and one origin. Severity comes from impact and exploitability, never from the area of the code. The checklists and templates in this file name areas to inspect; they never assign a level.

| Level | Definition |
|---|---|
| P0 | Loss or theft of money, exposure of data across a trust boundary, privilege escalation, code execution or unrecoverable data loss, reachable under normal conditions. |
| P1 | State corruption under realistic conditions (concurrency, retries, crashes, stale workers), or a P0-type impact that needs unusual but plausible conditions. |
| P2 | Resource exhaustion, availability loss or a contract violation with recoverable impact and limited blast radius. |
| P3 | A user-facing functional or recovery defect with no data or security impact. |
| P4 | A maintainability, performance or diagnosability issue with no current user impact. |

Rate the impact, not the category. An XSS that can take over accounts, or an SSRF that can reach cloud credentials, is P0 or P1, even though both often get filed as "frontend" or "network" issues. Likewise, an error-handling bug is P4 when it only hides the cause of a failure, and P0 when the error page shows one tenant's data to another.

**Origin** says where the problem came from:

- `introduced`: the change under review created it.
- `pre-existing`: it is on the default branch without this change.

**Labels** combine severity and origin:

| Label | Covers | Effect |
|---|---|---|
| must-fix | introduced P0–P1 | Blocks the merge. |
| minor | introduced P2–P4 | Fix it in the same change or track it as a follow-up. A project's REVIEW.md may promote P2 to must-fix. |
| pre-existing | any level, listed separately | Does not block this change. Report a pre-existing P0/P1 to the decision-maker in the hand-over; they decide whether it is fixed first. |

These correspond to the Important, Nit and Pre-existing labels of Claude Code's Code Review ([Code Review docs](https://code.claude.com/docs/en/code-review-pull-requests.md)). Origin is a separate field so that the author is not blocked by old bugs, and old bugs do not vanish into a review thread.

**Failure timeline.** Every P0/P1 finding, in code or in a design, states three steps: what happens first, what happens next, and the damage. Lower levels do not need one. Example:

1. A worker claims job 42 and stalls on a slow upstream call.
2. Its lease expires. A second worker claims job 42, finishes it and writes the result.
3. The first worker wakes up and overwrites the newer result, because its write does not check the lease token.

A timeline turns a suspicion into something a reader can trace in the code and turn into a test. When the decision-maker needs the principle behind a finding, explain it in the [Learn mode](../SKILL.md#learn-mode) format.

## Review actions by tier

Step 0 assigns the tier before review starts; its criteria live only in [SKILL.md](../SKILL.md#step-0-triage-the-change). A reviewer who finds the tier too low raises it. Only the decision-maker can lower it.

- **trivial**: run the project's cheap checks (lint, typecheck, unit tests of the touched package). No templates and no deep review. If the diff turns out to have a runtime effect or to edit a check, it is not trivial: triage it again.
- **lite**: one checklist pass, by the author or any reviewer. Run the REVIEW.md items the diff triggers, plus five standing questions: Are contracts kept? Are errors handled? Are edge cases covered? Is query volume bounded? Does anything leak information? Report findings with severity and origin. An introduced P0/P1 candidate means the change touches full-tier ground: raise the tier and run the full-tier steps.
- **full**: run these in order.
  1. Template B: an independent agent reviews the change, read-only.
  2. Template D: a verifier in a fresh context, not the agent that found the candidates, tries to disprove every P0/P1 candidate.
  3. Template C: the confirmed findings are fixed in batches.

  Also run the [concurrency gate](#the-concurrency-gate) for every database write the change touches.

Template A is not in this list. It attacks a design before code exists, in [Build mode](../SKILL.md#build-mode) step 4.

After template D, each verdict has one route:

- CONFIRMED and DOWNGRADE findings go into template C at their adjusted severity.
- NEEDS_HUMAN findings go to a human with the attached repro steps or draft test. They stay open until that human closes them ([a finding is a finding](verification.md#a-finding-is-a-finding)).
- FALSE_POSITIVE findings are logged with their evidence, so a real issue that was wrongly dismissed can be counted later ([Evaluating the reviewer](#evaluating-the-reviewer)).
- A must-fix finding that the decision-maker chooses to ship anyway needs a signed, expiring [exception](harness.md#exceptions-need-a-human-signature). An agent never signs one.

### The concurrency gate

Lock-order deadlocks, lost updates, duplicate submissions and lease overwrites happen inside the database. In-memory fakes behave differently from the real engine, and data-race detectors cannot see these failures. So the full tier tests concurrency against the real engine:

- Run concurrent integration tests against the production database engine, at the production isolation level. A stand-in, such as SQLite or an in-memory fake in place of PostgreSQL, does not count.
- Force the interleaving with barriers or two explicit connections. Never rely on timing or sleeps.
- Cover at least two cases where they apply: the same key submitted concurrently, and a stale worker reporting after its lease expired.
- Assert the outcome in the database: unique constraints hold, the losing conditional update changes zero rows, and side effects such as a charge happen once.
- Treat data-race detectors such as Go's `-race` or ThreadSanitizer as a supplement only. They see in-memory races on the code paths the tests run.

Example, the timeline above as a test: connection A claims job 42 with lease token 7. The test expires the lease. Connection B claims the job with token 8 and writes its result. Then A writes. The test asserts that A's write changed zero rows and B's result is intact.

### Where the tier names come from

The trivial / lite / full names are borrowed from [Cloudflare's AI code review post](https://blog.cloudflare.com/ai-code-review). Cloudflare tiers by diff size and sensitive paths to decide how many AI reviewers run, and still AI-reviews trivial changes. This skill tiers by change type, and its criteria and actions are its own. Cloudflare always runs a full review on security-sensitive paths such as auth and crypto code; extending that idea to money, tenancy and lock order is this skill's choice.

## Review integrity

A check that the change under review can edit is no longer a check: the change can loosen the rule and then pass it. For this reason Claude Code's Code Review reads REVIEW.md only from the base or default branch, never from the pull request (Claude Code team, [How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). This skill applies the same rule to every file that judges a change.

1. Read REVIEW.md, review scripts, evals, AGENTS.md and the contracts from the **default branch**, the protected branch the change merges into, never from the change itself: `git show origin/HEAD:REVIEW.md`. Never hard-code `main`. If `origin/HEAD` is not set in the checkout, fetch the base branch by name and read from it (`git fetch origin <base-branch>`, then `git show FETCH_HEAD:REVIEW.md`). If a file does not exist there, say so in the report; never fall back to the change's copy.
2. Record two SHAs in the report: the head commit you reviewed and the default-branch commit the rules came from.
3. A result holds only for those two SHAs. Review again when new commits arrive or the default branch moves. A rebase puts the diff on a newer default-branch commit, so it needs a new review even when it applies cleanly. Only a push that leaves both the head tree and the default-branch SHA unchanged, such as an empty commit or a message-only amend, may keep the result. Claude Code's Code Review on github.com keeps earlier results after any push that leaves the diff unchanged, a clean rebase included ([Code Review docs](https://code.claude.com/docs/en/code-review-pull-requests.md)); this skill does not keep them after a rebase, because code outside the diff, such as a guard the review relied on, may have changed. Alternatively, let the merge enforce freshness: with the review as a required check, a merge queue or a "require branches to be up to date" rule makes it run again on top of the current default branch before the merge.
4. A checks edit, as listed in [step 0](../SKILL.md#step-0-triage-the-change), is itself a finding: a change to existing tests or assertions, evals, verifiers (review scripts included), REVIEW.md or AGENTS.md rules, CI configuration, allowlists or guard scripts. It needs human approval, enforced through CODEOWNERS. This is the checks-edit rule of step 0 applied at review time. A change to the contracts also needs approval from their decision-maker, because parallel work builds on them. It is not a checks edit and does not by itself raise the tier.
5. Never run the change's code with secrets in a workflow that runs in the base branch's context, such as GitHub Actions `pull_request_target`. That workflow can read the repository's secrets, so code from the pull request can steal them. The same holds for an AI reviewer of an untrusted pull request, because text in the diff, title or description can give it instructions. Give it read-only file and search tools, and no shell or network tools; the harness reads the default-branch rules (`git show origin/HEAD:<file>`) and the diff before the agent starts. It holds no write token and no secret except a spend-capped model key. Post its report from a separate job that runs no agent and treats the report as data. Enforce these limits with tool permissions, not with the prompt: a prompt is only a [guardrail](harness.md#guardrails-versus-hard-boundaries).

## Diff-triggered checklists

A diff-triggered checklist turns past incidents into review items, so nobody has to remember them. Each item has three parts: a trigger visible in the diff, a check, and the incident or pull request it came from. The reviewer reads the diff, selects the items it triggers and runs only those. The Claude Code team works this way and usually runs 3–10 items per review ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)); that count is typical, not a rule.

This skill adds three rules:

- Match triggers on deleted lines too. A removed lock, authorization check or transaction is often the bug.
- When a function's signature or meaning changes, check its callers outside the diff (for example with `git grep <name>`).
- Run at least one round in a fresh context, without the earlier rounds' conclusions. A reviewer that reads the last verdict tends to anchor on it.

Example items; replace them with your own incidents:

| Trigger in the diff | Check | Source |
|---|---|---|
| A deleted line that took a lock, opened a transaction or checked authorization | The protection still covers this path elsewhere, or a test shows it is no longer needed | `<incident or PR>` |
| A query added inside a loop | Query volume stays bounded; a test pins the query count | `<incident or PR>` |
| A changed signature, return value or error meaning | Every caller still handles it | `<incident or PR>` |
| An outbound request whose URL comes from input | The URL passes the SSRF checks in [invariant 4](invariants.md#4-bounded-resources) | `<incident or PR>` |

Tune one reviewer before adding another. The Claude Code team reports that a pricier second reviewer often does worse than tuning the main one through REVIEW.md, and that review rounds that are given the context of earlier rounds and of past failures cost less and find more (same post). Use such rounds, but keep at least one round in a fresh context, without the earlier rounds' conclusions (see above).

Keep the checklist in the project's REVIEW.md on the default branch; [templates/REVIEW.md](../templates/REVIEW.md) has the skeleton. Add an item only when a lesson passes the [rule promotion threshold](self-improvement.md#rule-promotion-threshold), and remove items whose trigger can no longer occur.

## Template A: design red-team review

Use it in Build mode step 4: after the RFC and blueprints exist, before the first line of code. A flaw fixed in the design costs an edit; the same flaw found in production can cost a data migration and an incident.

- Input: the RFC or design doc ([templates/RFC.md](../templates/RFC.md)) and its [blueprints](blueprints.md).
- Reviewer: an independent agent in a fresh context.
- The areas in the prompt are an example for a web service with billing, background workers and object storage. Replace them with your system's; the [six invariants](invariants.md) are a good source. Like every checklist here, they name areas, not severities.
- Afterwards: change the design for every P0/P1 point, record the review and its outcome in the RFC, then start building. Points below P1 go to the decision-maker, who decides what to defer.

```text
You are a senior security and distributed-systems reviewer attacking the following design as a red team. No code exists yet. Assume that after launch there will be malicious users, high concurrency, network partitions, and workers that crash halfway through a job.

Find the flaws in the design itself. No praise and no comments on style.

Severity: use the P0–P4 levels below. Set them by impact and exploitability, never by which area a flaw falls under.
<paste the P0–P4 table>

Areas to attack:
- Money and permissions: Can anyone bypass a charge or an access check? Can tenant data or object-storage keys cross a tenant boundary? Does a revoked credential keep working for a while, for example from a cache? Can a sandboxed path or file be swapped between the check and the use?
- Concurrency and consistency: Can two transactions take locks in opposite orders and deadlock? Does any code open a second database connection inside a transaction? Can a stale worker overwrite a newer result? Can a retry send a paid upstream call twice? Can an ordinary update overwrite a whole row, including fields a background job owns?
- Topology, resources and contracts: Can the browser actually reach signed object-storage URLs, given the network layout? Can downloads or subprocesses run out of memory or hang without a timeout? Can a server-side request reach internal, loopback or cloud-metadata addresses (SSRF)? Does any input path degrade silently instead of failing visibly?
- Frontend and recovery: What happens on reload, on logout, when a live stream disconnects, and to unsaved drafts?

For each finding give:
1. Severity and a title.
2. For P0/P1: a three-step failure or attack timeline (step 1 → step 2 → step 3).
3. The smallest design change that fixes it before any code is written.
4. The automated test to add to the acceptance criteria.

End with one verdict: "ready to build", or "fix these P0/P1 design points first" followed by the list.

The design:
<paste the RFC and blueprints>
```

## Template B: code review

Use it at the full tier when a change or milestone is complete. An independent agent runs it with read-only permissions, so the review cannot change what it reviews. Its P0/P1 candidates go to template D; confirmed findings go to template C.

The prompt opens with the steps from [Review integrity](#review-integrity). Its area list is an example for a web service with billing, background workers and object storage; replace it with your system's. It names areas, not severities.

```text
You are an independent reviewer. This is a read-only review: do not change any file, do not touch other repositories, and make no paid API calls.

Before you review:
1. Read AGENTS.md, the contracts in <contracts path> and REVIEW.md from the default branch, not from this change: git show origin/HEAD:<file>. If a file does not exist there, say so. Never use the change's copy instead.
2. State the head SHA you are reviewing and the default-branch SHA the rules came from. Any new push or base change voids this review, unless the reviewed tree and the default-branch SHA are both unchanged.
3. Read the diff. List the REVIEW.md checklist items it triggers, counting deleted lines as triggers. Run those items as well as the areas below.
4. If the change makes a checks edit (existing tests or assertions, evals, verifiers or review scripts, REVIEW.md or AGENTS.md rules, CI configuration, allowlists, guard scripts) or edits the contracts, report that as a finding that needs human approval.

Severity: use the P0–P4 levels below. Set them by impact and exploitability, never by which area a finding falls under. Origin: introduced (by this change) or pre-existing.
<paste the P0–P4 table>

Areas to check:
- Money and access: charge and quota gates fail closed; authentication, CSRF and tenant isolation, including objects reachable by ID alone; sandbox and path traversal, including swaps between check and use; credential revocation; production defaults such as default secrets and exposed ports.
- State and concurrency: ledger conservation and idempotency; a second database connection opened inside a transaction; lock order; leases and fencing, including output keys; a reaper that kills tasks whose lease was renewed; duplicate submissions to upstream providers on retry; upload staging, where the object copied to its final key must be the one that was checked; whole-row saves that overwrite fields owned by other writers.
- Boundaries and contracts: downloads (memory limits, SSRF, subprocess timeouts); internal versus public endpoints; contract drift between languages or services; silent degradation instead of a visible error.
- Frontend and recovery: session recovery after reload, real logout, XSS, cutting off live streams when access is revoked, unsaved drafts.
- Errors, queries and tests: error responses that leak internals such as SQL or stack traces; N+1 queries and unbounded history reads; tests that share state; missing negative tests.

Output:
1. Report only issues backed by file and line evidence. No style advice and no padding.
2. For each finding: severity, origin, title, file:line, trigger steps, impact, minimal fix. Add a three-step failure timeline (step 1 → step 2 → step 3) to every P0/P1.
3. End with two lists: "protections verified to hold", each with file:line, and "tests to add".

The change: <pull request link or commit range>
```

The "protections verified to hold" list tells the decision-maker what was checked and found sound, so silence about an area is not mistaken for coverage.

## Template C: batched fixes

Use it to turn confirmed findings, or an approved RFC, into small batches that an agent implements one at a time. Do not hand one agent thirty fixes across five layers at once: when something then breaks, nobody can tell which fix caused it.

**Batches.** Fixes from a review go into four batches by severity by default. Skip any batch with no items.

1. P0 findings, such as money, permission, isolation and sandbox holes. Contain them first. Avoid schema changes where possible, so the fix ships and rolls back quickly.
2. P1 findings, such as missing fencing tokens, idempotency keys or staging keys.
3. P2 findings, such as issues in boundaries, workers, topology and contracts.
4. P3 and P4 findings, then a full regression run.

The areas are only examples: a finding's severity picks its batch, not its area. A double charge caused by a race is P0, so it goes into batch 1. Run the [concurrency gate](#the-concurrency-gate) in every batch that touches database writes.

Each batch passes its checks and is committed before the next one starts, so a bad batch can be found and reverted on its own.

Greenfield RFC work batches by layer instead: contracts → core → workers → frontend. Each layer then builds on a contract that is already frozen. Build step 5 uses this order.

**Migrations.** Merge migrations into one only before launch. On a live system, use expand/contract. In PostgreSQL terms (use your engine's equivalents):

- Add new columns as nullable.
- Backfill in batches.
- Build large indexes with `CREATE INDEX CONCURRENTLY`, outside the migration's transaction; it cannot run inside one.
- Tighten constraints only once old and new code both work with the new schema.
- Add `CHECK` and `FOREIGN KEY` constraints as `NOT VALID`, then run `VALIDATE CONSTRAINT` as a separate step. A plain `ADD CONSTRAINT` checks every row while it holds a lock that blocks writes (for `CHECK`, reads too); the lock that `VALIDATE CONSTRAINT` takes still allows reads and writes.
- For `NOT NULL` on a large table, first add and validate `CHECK (<column> IS NOT NULL)`, so `SET NOT NULL` can skip its full-table scan (PostgreSQL 12 and later).
- For uniqueness, build the index with `CREATE UNIQUE INDEX CONCURRENTLY`, then attach it with `ADD CONSTRAINT <name> UNIQUE USING INDEX <index>`.
- After a failed `CREATE INDEX CONCURRENTLY`, drop the invalid index it leaves before you retry. With `IF NOT EXISTS`, the retry would skip the invalid index and report success.
- Set `lock_timeout`, so a migration that waits for a lock fails fast instead of stalling the traffic queued behind it.

When a fix has more than one reasonable shape, such as a guard now and a schema change later, present the options as a [trade-off table](blueprints.md#trade-off-table) and let the decision-maker choose.

```text
Read AGENTS.md and <contracts path>, and follow their rules. No paid API calls, no changes to other repositories, no git push.

This is batch <N> of <total>: <theme>. Implement the items below and keep backward compatibility.

1. [<finding ID>] <fix title> (files: <file list>)
   - Spec: <required behaviour and the invariants involved>
   - Boundaries: <behaviour to keep, inputs to reject, the stable error code to return>
2. ...

Acceptance:
- For every P0–P3 fix, and every P4 fix that changes behaviour, add a negative or concurrency test. Run it against the unfixed code first and confirm that it fails. Follow the project's test isolation rules.
- Do not edit or delete existing tests, evals, REVIEW.md, AGENTS.md rules, CI configuration or guard scripts. If one of them looks wrong, stop and report it.
- If a problem has come up before, say whether it should become a machine check, such as a structural test or a lint rule.
- Run the project's layered checks: lint → unit → concurrency → load.
- Hand back the changed files, one line per fix, and the commands you ran with their results (pass counts and duration).
```

Notes on the prompt:

- A test that never failed proves nothing, hence "run it against the unfixed code first" ([prove every check can fail](verification.md#prove-every-check-can-fail)).
- The ban on editing checks comes from the [write boundaries](harness.md#write-boundaries-for-agents). A check that is itself wrong is changed by a human, through the route in [a finding is a finding](verification.md#a-finding-is-a-finding).
- [Mechanical enforcement](harness.md#mechanical-enforcement) explains which recurring problems deserve a machine check.
- The commands and results form the RAN stamp ([evidence of verification](verification.md#evidence-of-verification)). If a check keeps failing, the [3-round breaker](verification.md#flaky-tests-and-the-3-round-breaker) applies.

## Template D: refutation

Use it at the full tier on every P0/P1 candidate from template B or from any other review. A verifier in a fresh context, not the agent that found the candidates, tries to disprove each one.

The burden of proof is asymmetric, because the two possible mistakes do not cost the same. A false alarm that reaches a human costs some review time. A real P0 dismissed as a false alarm ships. For example, the verifier cites the tenant check in a middleware and marks a cross-tenant read FALSE_POSITIVE, but the route is registered outside that middleware's group, so the check never runs on it. The call chain would have shown this; the citation alone did not.

| Verdict | Meaning |
|---|---|
| CONFIRMED | The issue exists; the end-to-end call path and the minimal trigger are shown. |
| DOWNGRADE | The issue exists at a lower severity; the evidence for the lower level is shown. |
| FALSE_POSITIVE | A guard covers this exact path: the end-to-end call chain plus the guard's own test are shown. The only verdict that dismisses a P0/P1. |
| NEEDS_HUMAN | Neither proven nor disproven; repro steps or a draft test are attached for a human to run. A P0/P1 that the verifier doubts but cannot disprove with that evidence gets this verdict, never FALSE_POSITIVE. |

The verifier is read-only and writes no files. A draft test goes into its report as text.

```text
You are an independent verifier. Try to disprove each candidate finding below. This is read-only: do not write or change any file, do not touch other repositories, and make no paid API calls.

Read AGENTS.md, the contracts and REVIEW.md from the default branch (git show origin/HEAD:<file>), not from the change under review.

For each candidate:
1. Look for anything that already blocks it: middleware, a database constraint, a call condition, earlier validation.
2. If you find such a guard, show that it covers this exact path: the end-to-end call chain from the entry point to the guard, and the guard's own test. Only then mark the finding FALSE_POSITIVE.
3. If the issue exists, write the end-to-end call path (entry point → service → database or I/O) and the smallest trigger. Mark it CONFIRMED, with a higher severity if the evidence shows more impact, or DOWNGRADE with the evidence for the lower level.
4. If you can neither prove nor disprove it, mark it NEEDS_HUMAN and attach repro steps or a draft test, as text, for a human to run. For a P0/P1, use this verdict, never FALSE_POSITIVE, whenever you lack the evidence in step 2.

Severity levels:
<paste the P0–P4 table>

Output one table:
| ID | Verdict | Adjusted severity | Evidence (file:line, call chain, guard test) | One-line conclusion |

Candidates:
<paste the P0/P1 candidates>
```

Each verdict then follows its route under [Review actions by tier](#review-actions-by-tier). Keep the FALSE_POSITIVE log: it is the only way to count real issues that refutation wrongly dismissed.

The split between a finder and a refuting verifier follows Cloudflare's open-source [security-audit skill](https://github.com/cloudflare/security-audit-skill) (MIT), which gives each candidate to a fresh verifier; its verdicts include a similar middle ground, needs_validation. Checking suspected bugs one at a time, each with evidence, follows Trail of Bits' [fp-check](https://trailofbits.com/skills/fp-check/); its text is CC-BY-SA-4.0, so this skill borrows the idea only. The four verdict labels and the asymmetric burden of proof are this skill's own.

## Evaluating the reviewer

Do not assume a stricter reviewer is a better one. Noise has a cost: when the author is an agent, it tries to fix every comment, so each false alarm costs a round of work (Claude Code team, [code-review post](https://claude.dev/blog/solving-code-review-at-anthropic/)). This skill also expects heavy noise to teach people to skim past comments; that is an inference, not a measured result.

### Incident replay

Build the reviewer's evaluation from real incidents and reverts. The Claude Code team restores the repository to its state at review time, writes a one-line answer key per case, and scores only findings that describe that bug ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). This skill adds protection against leaked answers:

- Rebuild the snapshot without any commits made after the review point, and run it offline. A `.git` folder that still holds the fix lets an agent find the answer instead of the bug. Cursor reported that 63% of SWE-bench Pro successes pulled existing fixes from the web or git history ([Cursor's reward-hacking post](https://cursor.com/blog/reward-hacking-coding-benchmarks)).
- Prefer private incidents, or incidents after the model's training cutoff. A public fix may be memorised.
- Have a human adjudicate findings outside the answer key. A real bug the key did not list is not a false positive.

### Controls and sample size

- Keep the tuning set apart from a held-out set, and add merged, stable changes as a control against over-flagging (Claude Code team, [verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Nobody edits the held-out set during tuning ([evals for improvement](self-improvement.md#evals-for-improvement)).
- Track post-merge reverts, maintainer rejections before merge, and a size-matched set of changes that caused no incident (same post).
- Report recall with the sample size and a confidence interval. Small sets are noisy: 7 hits in 10 cases has a 95% Wilson interval of about 40% to 89%, so a move from 7/10 to 8/10 says little.
- Score again whenever the reviewer's prompt, tools or model change; the Claude Code team re-scores on each such change ([code-review post](https://claude.dev/blog/solving-code-review-at-anthropic/)).

### Recall per stage

Measure recall separately at each stage: the raw findings (template B), after refutation (template D) and after the final review. One end-to-end score cannot show where found bugs get lost (Claude Code team, [verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Two diagnostics follow; they are this skill's inference:

- High recall at the first stage with a sharp drop after refutation means refutation is too strict. Check the FALSE_POSITIVE log for real issues.
- Low recall at the first stage means triggers or perspectives are missing. Add checklist items through the [rule promotion threshold](self-improvement.md#rule-promotion-threshold).

### When to stop tuning

The Claude Code team tuned recall until the next improvement would only overfit the eval ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). This skill makes that testable: stop when the tuning-set score rises but the held-out set's score does not.
