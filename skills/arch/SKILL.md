---
name: arch
description: >-
  Architecture and verification workflows for building software with AI coding
  agents. Use when designing or changing a system with an agent, especially one
  that handles money, permissions, concurrency, background jobs or file uploads;
  when reviewing a risky change or design; when setting up tests, evals, CI
  gates, REVIEW.md or AGENTS.md, or handling a flaky test; when deciding how
  much process a change needs; when iterating on an agent-built product such as
  a game, a content pipeline, an enterprise service or an agent workflow; or
  when a distributed-systems concept, or the principle behind a review finding,
  needs a plain-language explanation. Triages each change by risk first, so
  small edits stay light. Produces plain-language trade-offs for the human to
  decide, design blueprints, review reports, check plans and improvement loops.
  Not for vendor-specific API or syntax questions, or for routine edits that
  raise no design, safety or verification question.
---

# Arch — Architecture and verification workflows for AI-assisted development

This skill helps people who build software with AI agents write down their architecture decisions, verification evidence and review steps so that others can check them.
Start every task that makes or reviews a change (to code, checks, instructions or a design) with [step 0](#step-0-triage-the-change): triage the change by risk, then [choose one mode](#choose-a-mode). Learn mode needs no tier.
Do not use it for vendor-specific API or syntax questions, or for routine edits that raise no design, safety or verification question.

Sources: [docs/en/sources.md](../../docs/en/sources.md). Rules without a link are the author's practice.

## Language and Communication

- Respond in the user's preferred language.
- Preserve established technical terminology.
- Explain unfamiliar concepts in plain language before introducing implementation details.
- Explain trade-offs through concrete failure scenarios.
- Follow the repository's existing language conventions for code, documentation, and commit messages.

## Core rules

Goal: reduce the chance that unverified output reaches the default branch.
A change is done when re-runnable checks have run and their results are recorded, or when it is labelled "unverified". Recorded evidence lets human review focus on design trade-offs and high-risk paths.
The **decision-maker** is the human who owns a decision. You prepare decisions; the decision-maker takes them.

### Always

These rules hold in every mode and at every tier, trivial included.

1. Before asking the human to choose between technical options, explain each option in plain language: a concrete failure scenario, its cost now and its cost of changing later. For a real decision (one where the options fail in different ways or cost different amounts to reverse), offer at least two options, recommend one, and let the human decide. Example decision: when the quota service is down, refuse the request (fail-closed) or let it through (fail-open)? See [Trade-off table](references/blueprints.md#trade-off-table).
   - Why: the decision-maker cannot weigh options described only in jargon.
2. Never claim done without evidence: list the checks you ran and their results, or say "unverified". See [Evidence of verification](references/verification.md#evidence-of-verification).
   - Why: without evidence, the reviewer must redo the work or trust it blindly.
3. Never skip, delete or quarantine a failing or flaky test, add sleeps to it, or retry it blindly; after 3 failed fix rounds on the same check, stop and hand over what you tried and your root-cause hypotheses. See [Flaky tests and the 3-round breaker](references/verification.md#flaky-tests-and-the-3-round-breaker).
   - Why: each of these hides the failure instead of explaining it, and the human needs to know when you are stuck.
4. Never edit a check that judges your own change (assertions, evals, verifiers, REVIEW.md, CI config, allowlists) to make it pass; propose the change and wait for a human. See [Write boundaries for agents](references/harness.md#write-boundaries-for-agents).
   - Why: a check that the author of a change can rewrite says nothing about that change.
5. A new check counts only after it has been shown to fail on a known-bad version. See [Prove every check can fail](references/verification.md#prove-every-check-can-fail).
   - Why: a check that has never failed may be unable to fail, so its green result means nothing.
6. A finding is a finding: keep every failing check and review finding open until it is fixed or disproved with evidence. Never loosen a check to get a green run (a check that is itself wrong changes only through a human-approved proposal), and never dismiss a review finding without refutation evidence. See [A finding is a finding](references/verification.md#a-finding-is-a-finding).
   - Why: either one makes the run green without making the code right.
7. Never fill in an approver, sign an exception or give an approval on a human's behalf; stop and ask. See [Exceptions need a human signature](references/harness.md#exceptions-need-a-human-signature).
   - Why: an approval means something only because a named human accepted the risk.
8. Prompts, instruction files and hooks are guardrails, not security boundaries; hard boundaries are permissions the agent does not hold, such as a database role that cannot change the schema. See [Guardrails versus hard boundaries](references/harness.md#guardrails-versus-hard-boundaries).
   - Why: a confused or prompt-injected agent can ignore an instruction, but it cannot use a permission it does not hold.
9. Link every fact or figure taken from an outside source (an article, a paper, documentation) to that source; if you cannot, present it as your own judgement, not as fact.
   - Why: an unlinked figure cannot be checked, and readers repeat it as fact.

### By risk tier

The tier comes from [step 0](#step-0-triage-the-change), which lists the actions for each tier. Only full-tier design changes require a written design and a red-team design review before any code.

- **Trivial**: the project's cheap checks only.
- **Lite**: non-goals, the affected [invariants](references/invariants.md) (the six high-risk properties a design must keep) and the [blueprint](references/blueprints.md) (a diagram or table that makes a design decision checkable) that matches the change, if any; one review pass.
- **Full**: for a design change, all six [Build steps](#build-mode), including a red-team review in which an independent agent (another agent or session that did not produce the work and starts in a fresh context, without the conversation and reasoning that produced it) attacks the design before any code exists. [Model checking](references/verification.md#model-checking-optional) is optional.
- **Any tier**: the first P0 or P1 bug (the two highest [severities](references/review.md#severity-and-origin)) of a bug class (bugs with the same root cause, such as lost updates) gets a regression test at once. Then decide right away whether to add a machine check that catches the whole class: a type, structural test, lint rule or test. See [Rule promotion threshold](references/self-improvement.md#rule-promotion-threshold).

## Step 0: Triage the change

Assign a tier before any other work. The tier sets how much design, review and verification the change gets, so a fix to user-facing text stays a small fix.

| Tier | Criteria | Actions |
|---|---|---|
| trivial | No runtime effect: user-facing text (copy), comments, documentation, formatting, static styles, renames of private, non-serialized identifiers that change no test line. | Run the project's cheap checks (lint, typecheck, unit tests of the touched package). No design document, no deep review. |
| lite | Runtime effect but no full-tier trigger: ordinary CRUD, UI interaction, query tuning, a single-module refactor that changes no test line, adding new tests. | One checklist pass over contracts, error handling, edge cases, query volume and information leaks. Design, if any: non-goals, the affected invariants and the blueprint that matches the change, if any. |
| full | Touches money, billing, quota or ledgers; authentication, authorization, CSRF or tenant isolation; transactions, lock order, concurrency, queues or background workers; sandboxes, file paths or uploads; paid external calls; deployment or network topology; data migrations on a live system; or changes what a check enforces. | Review runs templates B (code review), D (refutation) and C (batched fixes), in that order, and the [concurrency gate](references/review.md#the-concurrency-gate) runs for every database write the change touches. If the change creates or alters a design (a component, a state or transition, a critical sequence or a contract), first run all six Build steps; when unsure, treat it as a design change. A fix that keeps the design first updates the affected blueprint (at least its failure-mode row) and the contracts. A checks edit needs human approval, and a changed check needs a new must-fail proof. |

Tiers follow the kind of change, not its size: a one-line change to lock order can do more damage than a long edit to user-facing text.

**Checks by tier.** Run the [verification layers](references/verification.md#verification-layers) the tier requires, cheapest first:

- Trivial: the project's cheap checks.
- Lite: the cheap checks, plus unit and property tests of the touched modules, plus the [verify flow](references/verification.md#e2e-tests-and-the-feature-map) when the change can affect a user path.
- Full: the lite checks, plus the [concurrency gate](references/review.md#the-concurrency-gate) for every database write the change touches, E2E tests on the affected key flows if the product has user flows, and load tests if the project has them.

**Checks-edit rule.** Edits to checks are never trivial. Adding new tests is at least lite. A new test is either a new file that matches the project's test-file pattern (in Go, a new `_test.go` file next to the code, not only files under `tests/`), or new test cases added to an existing test file. Added cases change or delete no existing line and reuse no existing test name. Either way, the additions leave the results of existing tests unchanged, and the number of collected and executed tests may not drop (the [test-count ratchet](references/harness.md#the-test-count-ratchet)). Modifying or removing existing tests or assertions, or changing evals, verifiers, REVIEW.md or AGENTS.md rules, CI configuration, allowlists or guard scripts, is full and needs human approval. Any change to an existing test line counts as modifying a test, including call-site, import or setup updates for a refactor or rename; so does any snapshot, golden or baseline update. A test rename or move must show that the number of collected tests did not drop.
Why: a change to a check changes what "passing" means, yet it can look like a documentation edit or a harmless rename.

**Assignment rule.** Assign the tier from the project's path and pattern table in REVIEW.md when there is one. When a change matches several tiers, the highest wins. When unsure, go up one tier. The author of a change, agent or human, may not lower its tier; only the decision-maker can.

- The table maps paths to tiers, for example `auth/`, `billing/` and `migrations/` to full. Without one, use the criteria above. Adding one from [templates/REVIEW.md](templates/REVIEW.md) is itself a checks edit.
- If the work grows into a higher tier, triage again and say so.
- Record the tier and its reason in the hand-over or PR description, for example "Tier: full (changes the lock order in the billing worker)".
- The tier names come from [Cloudflare's AI code review post](https://blog.cloudflare.com/ai-code-review); the criteria and actions are this skill's own.

## Choose a mode

| Mode | Use when | Output | Read |
|---|---|---|---|
| Build | Designing or changing a system; writing an RFC or design doc; setting up AGENTS.md or structural checks (checks that enforce architecture rules, such as allowed imports) | An RFC with non-goals, invariants, blueprints and trade-offs; contracts; a batch plan with gates | The file named at each step |
| Review | Reviewing a diff, a PR or a milestone; writing a project's REVIEW.md | Findings with evidence, severity and origin; refutation verdicts; a batched fix plan | `references/review.md` |
| Improve | Running an improvement loop; trimming a bloated AGENTS.md; guarding against reward hacking (passing the checks without doing the task); signals and evals | One small change at a time, checked on the validation set and merged by a human | `references/self-improvement.md` |
| Learn | Explaining a concept, or the principle behind a review finding | A four-part plain-language explanation | [Learn mode](#learn-mode) |

Routing:

- Run one primary mode at a time.
- A design that is not built yet goes to Build, whose step 4 is its red-team review (template A). Existing code goes to Review.
- To review a design that is not built yet, run Build step 4 (template A) on the given RFC or design doc; do not redo steps 1–3.
- Bring in another mode only when the work needs it.
- If the request is still unclear, ask one question about the output the user wants.

### When to load each reference

Load a file only at the step that needs it.

- [references/invariants.md](references/invariants.md): Build step 2; any design or review that touches money, trust boundaries, concurrency, limits, contracts or recovery; the Learn concept map.
- [references/blueprints.md](references/blueprints.md): Build step 3; any real decision that needs a trade-off table.
- [references/verification.md](references/verification.md): choosing tests, writing or fixing a check, a flaky test, recording evidence.
- [references/review.md](references/review.md): Review mode; Build steps 4 (template A) and 5 (template C).
- [references/harness.md](references/harness.md): AGENTS.md and REVIEW.md rules, write boundaries, exceptions, structural checks, third-party skills.
- [references/self-improvement.md](references/self-improvement.md): Build step 1 (system kinds); Improve mode.
- `templates/RFC.md`, `templates/REVIEW.md` and `templates/AGENTS.md`: copy into the user's repository when writing that file.

## Build mode

Six steps; each names what to read at that point.

1. **Classify and scope.** Pick one primary system kind: game, content pipeline, enterprise service or agent workflow. If none fits, use the default baseline: E2E tests on key flows plus property tests (which check a stated rule on generated inputs), with no kind-specific loop. For a mixed system, the protected zone (the files and systems no agent may change) covers the zones of every kind involved. Write the non-goals, justify each new piece of infrastructure by the bottleneck it removes, and choose the tests. Read [System kinds](references/self-improvement.md#system-kinds) and [Tests worth investing in](references/verification.md#tests-worth-investing-in).
   - Why first: kinds differ in what a failure costs, which signals can verify a result, how an agent can game the checks and what it may change.
2. **Select the invariants.** Check all six in [invariants.md](references/invariants.md), and mark each one that does not apply "N/A, because …". At lite, check only the invariants the change touches.
3. **Draw the blueprints and trade-offs.** Draw the four blueprints (component and trust-boundary topology, core state machine, critical sequence, failure mode matrix) and a trade-off table for each real decision, in an RFC (design document) based on [templates/RFC.md](templates/RFC.md). Read [blueprints.md](references/blueprints.md).
4. **Red-team the design before code.** An independent agent attacks the design with [template A](references/review.md#template-a-design-red-team-review). Fix P0 and P1 design issues before writing code.
5. **Freeze the contracts, then build in batches.** First agree on and freeze the contracts (the API, event and data schemas that parts talk through), so parallel work does not collide. Write AGENTS.md as a short map, not a diary ([templates/AGENTS.md](templates/AGENTS.md), [size budget](references/harness.md#agentsmd-size-budget)). Build in small batches ordered as in [template C](references/review.md#template-c-batched-fixes), each gated by the [verification layers](references/verification.md#verification-layers), cheapest first, and keep agents inside the [write boundaries](references/harness.md#write-boundaries-for-agents). Give every new check a [must-fail proof](references/verification.md#prove-every-check-can-fail) on a historical bug or a deliberately broken variant (a copy of the code with one protection removed).
6. **Review and enforce.** Run [Review mode](#review-mode). Fix a recurring problem at the highest level that works, such as a type or a structural test rather than another line in AGENTS.md ([Mechanical enforcement](references/harness.md#mechanical-enforcement)). Keep canon (the current single source of truth: instruction files, skills, docs, contracts) in step with the code; date or archive stale not-canon notes (plans, drafts and other records not loaded automatically).

Depth by tier: trivial needs none of these steps; lite, only when the change alters a design, needs the non-goals, the invariants the change touches (no N/A sweep) and the blueprint that matches the change, if any; full design changes need all six.

## Review mode

Check a diff, a PR or a milestone at the depth its tier requires, and report findings with evidence.

1. Confirm the tier from [step 0](#step-0-triage-the-change).
2. Read the review rules from the default branch (for example `git show origin/HEAD:REVIEW.md`), never from the branch under review, so a branch cannot weaken the rules that judge it.
3. Act by tier ([Review actions by tier](references/review.md#review-actions-by-tier)):
   - Trivial: confirm the cheap checks ran.
   - Lite: one pass over the triggered items of the [diff-triggered checklist](references/review.md#diff-triggered-checklists).
   - Full: [template B](references/review.md#template-b-code-review) (deep, read-only review), then [template D](references/review.md#template-d-refutation) (refutation of each P0/P1 candidate), then [template C](references/review.md#template-c-batched-fixes) (batched fixes). Also require concurrency integration tests on the production database engine for every database write the change touches: deadlocks and lost updates happen in the database, where fakes behave differently.
4. Give each finding its file and line, trigger, impact and minimal fix, plus its severity and origin, introduced or pre-existing ([Severity and origin](references/review.md#severity-and-origin)). Every P0/P1 finding states a three-step failure timeline.
5. Have an independent agent try to disprove each P0/P1 finding ([template D](references/review.md#template-d-refutation)), to cut false alarms. Log every dismissed finding, so real issues that were wrongly dismissed can be counted ([Evaluating the reviewer](references/review.md#evaluating-the-reviewer)). Then batch the fixes.

Integrity rules ([Review integrity](references/review.md#review-integrity)):

- The verdict is bound to the reviewed head SHA and the default-branch SHA; a push that changes the reviewed tree, or a move of the default branch, voids it.
- The deep review runs in an independent agent with a fresh context. Any capable model will do.
- Only a FALSE_POSITIVE verdict that shows the end-to-end call chain and the guard's own test dismisses a P0/P1 finding. A verifier that doubts a P0/P1 finding but cannot show that evidence marks it NEEDS_HUMAN, which keeps it open for a human.
- Writing or changing a project's REVIEW.md is a checks edit: start from [templates/REVIEW.md](templates/REVIEW.md) and get human approval.

## Improve mode

Improve a product, its checks or its agent instructions from real signals (records of where agents or users hit friction). Every change is judged by locked evals, stays inside the write boundaries and is merged by a human.

1. Pick the system kind and run its loop:
   - [Game](references/self-improvement.md#game-and-simulation-loop): lock the acceptance questions before building (exam before build); each result passes a deterministic machine gate (G1) and a blind review by a fresh-context agent (G2).
   - [Content pipeline](references/self-improvement.md#content-pipeline-loop): only the human confirms spending, in the web UI; tool errors tell the agent which action to use instead.
   - [Enterprise service](references/self-improvement.md#enterprise-service-loop): guarded automatic rollback, then a fix PR a human reviews; every incident ends with a new check.
   - [Agent workflow](references/self-improvement.md#agent-workflow-loop): steps 2–8 below, set up in stages: a guard, signals, locked evals, an improver (a scheduled agent proposing one small change at a time) and dreaming (step 7).
2. Prefer changes to text files over changes to model weights (fine-tuning): edit instruction files, skills, tests and cards (short method notes under `cards/`, loaded only when a task touches their topic). Text changes are easier to review and can be reverted with git.
3. Keep friction records (signals: what was tried, what was expected, what happened, and the correction) in a git-ignored `signals/` folder, not in AGENTS.md. Always-loaded files follow default-no: content stays out unless it reliably changes agent behaviour ([Context hygiene](references/harness.md#context-hygiene)).
4. Agents write only inside the [write boundaries](references/harness.md#write-boundaries-for-agents), enforced by a guard script they cannot edit. Why: an agent that can edit its own evals can pass them without improving anything (reward hacking).
5. Make one small change at a time: compare results with and without it on the validation set, review it in a fresh context, let a human merge it, and propose the case that triggered it for Train or the regression set, in a separate change a human makes or approves ([Evals for improvement](references/self-improvement.md#evals-for-improvement)). The locked test set runs only before a release.
6. Promote a lesson to a prose rule or a machine check only past the [rule promotion threshold](references/self-improvement.md#rule-promotion-threshold).
7. Run dreaming on the schedule set in the [agent workflow loop](references/self-improvement.md#agent-workflow-loop): write a shorter new version of the memory and instruction files, and review it as a diff before adopting it.
8. Stop at the [red lines](references/self-improvement.md#red-lines), for example when too many changes are still waiting for verification.

## Learn mode

Explain a concept, or the principle behind a review finding, in four parts:

1. **Definition**: one plain sentence.
2. **What breaks without it**: a three-step failure timeline (step 1 → step 2 → step 3).
3. **Common standard solution**: the core mechanism, a small diagram and its cost.
4. **When to use it**: the signals that call for it during design or review.

For a review finding, explain the principle the finding broke. For what to learn next, follow the author's [concept map](references/invariants.md#concept-map-for-learn-mode).

Example of part 2 for a fencing token: worker A stalls while holding a lease → the lease expires and worker B takes over → A wakes up and overwrites B's result.

## Before you hand over

- [ ] Trade-offs are explained in plain language, and the decision is left to the human.
- [ ] The tier is recorded (except in Learn mode), and the depth of design and review matches it.
- [ ] Every new check has a must-fail proof, and every exception is complete and signed by a human.
- [ ] The hand-over lists the commands that ran and their results (a RAN stamp), or says "unverified".
- [ ] Only the files the task allows were touched, and no check was edited to make it pass.
- [ ] Every fact or figure taken from an outside source links to that source or is presented as your own judgement.
- [ ] The reply is in the user's language, with established technical terms kept.
