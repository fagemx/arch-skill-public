# Verification

Sources: [docs/en/sources.md](../../../docs/en/sources.md). Rules without a link are the author's practice.

This file says what counts as done and how to show it. The goal is to reduce the chance that unverified AI output reaches the default branch, by defining done as re-runnable checks plus evidence.

Only when the verification layers are strong, fast and stable can people focus on design and evidence and let several agents work in parallel without re-reading every line. Critical paths still need real human understanding.

The idea that the human's job moves from reading every line to defining done and reviewing evidence comes from the Claude Code team ([How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Practices credited to a named team or project are that source's own account; this skill has not tested them.

A **check** is any automated gate: build, lint, typecheck, structural test, test, eval, verifier or required review.

Contents:

- [Verification layers](#verification-layers)
- [Tests worth investing in](#tests-worth-investing-in)
- [Model checking (optional)](#model-checking-optional)
- [Flaky tests and the 3-round breaker](#flaky-tests-and-the-3-round-breaker)
- [Gates: cheap first, staged rollout, escape hatch](#gates-cheap-first-staged-rollout-escape-hatch)
- [Prove every check can fail](#prove-every-check-can-fail)
- [A finding is a finding](#a-finding-is-a-finding)
- [Evidence of verification](#evidence-of-verification)

## Verification layers

The **verification layers** are the checks that decide whether a change is done. Run them from cheap to expensive, so a cheap failure stops the run before an expensive layer starts. Each layer misses something, and the next layer exists to catch it.

| Layer | Catches | Misses |
|---|---|---|
| Static checks: build, lint, typecheck, structural tests (tests of code structure, such as import direction or banned calls) | Compile and type errors, banned patterns, known spellings of past bug classes | Runtime behaviour; the same bug written in a form the rule does not match |
| Unit and property tests | Logic errors inside one module; invariant violations on generated inputs | Wiring between modules, configuration, real database behaviour, races between processes |
| Integration tests, including concurrency tests on the real database | Wrong queries, missing constraints, lost updates, duplicate submissions, lock-order deadlocks, stale workers writing after their lease expired | Whole user flows; real third-party services that the tests fake |
| End-to-end (E2E) acceptance tests on key user flows | A broken feature behind green unit tests; wiring and configuration errors on the paths users take | Paths outside the feature map; anything behind a fake service; weak assertions |
| Load tests, where the project has them | Slow queries, exhausted connection pools, and missing limits or deadlines that show up only under realistic volume | Bugs that do not depend on volume; traffic and data shapes the test does not generate |
| Differential tests for migrations | Behaviour that changed between the old and new implementation | Bugs both versions share; inputs the sample never contains |
| Model checking (optional) | Design errors that appear only under rare interleavings | Whether the code matches the model; anything outside the model's bounds |
| Review | Design flaws, missing checks, and risks a reader can see in the diff and its callers | Whatever the reviewer did not read or could not run |

- The change's tier decides which layers must run. The checks for each tier are listed in [step 0](../SKILL.md#step-0-triage-the-change).
- Run concurrency tests against the production database engine. In-memory fakes do not lock, conflict or time out the way the real engine does. The full-tier concurrency gate is defined in [review.md](review.md#review-actions-by-tier).
- Review is the last layer, not a substitute for the others. Its templates and integrity rules are in [review.md](review.md).
- Evals that measure agent behaviour are covered in [self-improvement.md](self-improvement.md#evals-for-improvement).

## Tests worth investing in

When agents write most of the code, the author invests first in three kinds of test: E2E tests with a feature map, property tests and differential tests. This follows the Claude Code team, who say that if you can focus on only one kind of test, it should be E2E ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Classic guidance weighs it differently. The [test pyramid](https://www.martinfowler.com/bliki/TestPyramid.html), Google's [Just Say No to More End-to-End Tests](https://testing.googleblog.com/2015/04/just-say-no-to-more-end-to-end-tests.html), [Software Engineering at Google, chapter 14](https://abseil.io/resources/swe-book/html/ch14.html) and the [testing trophy](https://kentcdodds.com/blog/the-testing-trophy-and-testing-classifications) put most effort into unit or integration tests and keep E2E tests few. The three kinds below add to fast unit and integration tests; they do not replace them.

| Situation | Invest first in |
|---|---|
| A product built around user flows | A few E2E tests per critical journey, with a feature map |
| A library or pure logic | Unit and property tests |
| Code with invariants (balances, paths, idempotency, encodings) | Property tests |
| A migration or rewrite that should not change behaviour | Differential tests |
| Shared mutable state with retries, leases or rotation | Concurrency integration tests, then perhaps [model checking](#model-checking-optional) |

### E2E tests and the feature map

An **E2E test** drives the system through its real entry points, the way a user does. The Claude Code team prefers E2E because the feature either works or it does not, which is hard to fake ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Even so, weak assertions or fake services can still let an E2E test pass falsely, and an agent can game any test it can see or edit ([locked acceptance criteria](harness.md#locked-acceptance-criteria)). Unit tests can all pass while the feature is broken: Anthropic found that agents that tested only with unit tests or curl often missed end-to-end breakage ([Effective harnesses for long-running agents](https://anthropic.com/engineering/effective-harnesses-for-long-running-agents)).

- Keep a few tests per critical journey. Each one asserts a business outcome, such as "the order exists and stock dropped by one". A test that checks only for a 200 status or a page load can pass on an error page.
- Keep E2E tests lean and deterministic. Make each failure message name the step and the module that broke, so the fix starts in the right place.
- Libraries and pure logic have no user journey. Rely on unit and property tests there.

A **feature map** lists user paths with their entry points, selectors and expected results. Split it in two:

- an editable how-to guide that tells the agent how to drive the app;
- locked acceptance criteria that decide whether the feature works.

The Claude Code team uses one map as both guide and rubric ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). The split is this skill's addition, because an agent that can edit the rubric can pass by lowering it. The lock rule is in [harness.md](harness.md#write-boundaries-for-agents).

A **verify flow** is one re-runnable command that starts the app (or its container or simulator) and runs smoke checks. The agent runs it after every lite or full change that can affect a user path, so keep it fast and stable. The Claude Code team packages this as a verify skill ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)).

### Property tests

A **property test** states an invariant and checks it on generated inputs. Derive properties from the spec and the [six invariants](invariants.md). Examples:

- a balance never goes negative;
- a resolved path never escapes its root directory;
- repeating an operation has the same effect as doing it once;
- decoding an encoded value returns the original;
- the optimised version returns the same result as the simple one.

Generated inputs reduce the blind spot of hand-picked examples. Tests an LLM writes for its own code can share the code's defects, and checking high-level properties helps break that loop ([He et al.](https://arxiv.org/abs/2506.18315v1)). Property tests reduce shared blind spots; they do not remove them. A property written from the same misreading of the spec is wrong in the same way as the code, so it passes on the buggy code. In one study, about 39% of LLM-written property tests were valid, and about 26% were both valid and sound ([Vikram et al.](https://arxiv.org/abs/2307.04346v2)).

- Have a human or another agent write or review the properties.
- Check what the generator produces. Edge cases come from generator design, not from the tool. Label generated cases (Hypothesis `event()`, fast-check `fc.statistics`) and look at the distribution.
- Show that the properties catch faults, with deliberately broken variants or mutation testing ([Prove every check can fail](#prove-every-check-can-fail)).
- Raise the case count for key properties. Hypothesis, fast-check and rapid run about 100 cases per property by default ([Hypothesis settings](https://hypothesis.readthedocs.io/en/latest/tutorial/settings.html), [fast-check parameters](https://fast-check.dev/docs/api/interfaces/Parameters/), [rapid](https://github.com/flyingmutant/rapid)). Raise it with `max_examples`, `numRuns` or `-rapid.checks`. The Claude Code team describes libraries generating thousands of inputs ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)); that is their description, not a tool default.
- Rerun generated tests often. The Claude Code team notes that this adds little extra token cost ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)).
- Go example: use `rapid`. The standard [testing/quick](https://pkg.go.dev/testing/quick) package is frozen and does not shrink failing inputs.
- In-process properties miss filesystem races and concurrent retries against a database. Cover those with stateful property tests or concurrent integration tests.

### Differential tests

A **differential test** runs the old and new implementations on the same inputs and compares the outputs. Use it for migrations and rewrites that should not change behaviour, where nobody can compare every edge case by eye. The Claude Code team feeds both versions random inputs or samples of production traffic, normalises irrelevant differences and keeps a list of approved differences ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Add these safeguards:

- Treat each difference as a candidate to classify, not as a proven bug: a new bug, a bug in the old version, or an allowed difference. Both outputs can meet the spec, for example where behaviour is unspecified ([McKeeman's 1998 paper on differential testing](https://www.cs.tufts.edu/~nr/cs257/archive/bill-mckeeman/DifferentailTesting.pdf)).
- Give each allowed difference a written reason.
- Normalise timestamps, ordering and generated IDs before comparing.
- Replay production traffic only in shadow mode (the new version gets copies of real requests; its responses are compared, never served), with side effects stubbed or read-only. Never replay with live side effects: a replayed request can write data, send email, charge a card or call a paid API.
- Strip personal data from captured traffic before it reaches the test environment.

## Model checking (optional)

**Model checking** exhaustively checks a small model of a state machine, for example a TLA+ specification checked by TLC, its model checker. Property tests sample inputs at random, so they do not guarantee that every interleaving runs. TLC checks every behaviour of the model, within the bounds you set. AWS has used TLA+ with TLC on hard designs since 2011. TLC found a DynamoDB data-loss bug whose shortest error trace had 35 steps, after design reviews, code reviews and testing had missed it ([AWS engineers' report, excerpt on Leslie Lamport's site](https://lamport.azurewebsites.net/tla/amazon-excerpt.html)). It verifies the design, not the code: AWS notes that this does not show whether the code implements the verified design.

Use it when:

- a bug appears only under particular interleavings, so CI fails once in many runs;
- several requests act on the same lock, session or lease;
- rotation is interleaved with retries and timeouts.

Do not use it when:

- the code is plain CRUD with no shared mutable state, retries or rotation;
- there is no state-machine blueprint yet ([blueprint 2](blueprints.md#blueprint-2-core-state-machine)). If you cannot draw the state machine, you cannot model it.

Try cheaper tools first. Stateful property tests, and integration tests on the real database that force interleavings with barriers or two connections, test the code itself and often reach the same bug. Write a model when they cannot.

How to run it:

- Model one state machine at a time: the one most likely to fail.
- Write the invariants as properties. Safety: "a resource in use is never deleted". Liveness: "every orphan is eventually collected".
- Give liveness properties weak or strong fairness (WF or SF) on the actions that must eventually happen. Without fairness, TLC reports stuttering counterexamples, in which the system simply stops taking steps.
- Keep constants small, such as two workers and one retry; the state space grows fast. The project sets a time cap for the CI job.
- Pin the tool version, verify its checksum, and keep the tool itself out of the repository. Run the model with one command, as a CI job.
- Keep deliberately broken variants of the model ([Prove every check can fail](#prove-every-check-can-fail)), and record the commit the model was synced to ([Evidence of verification](#evidence-of-verification)).

These steps are the author's practice. Two public accounts describe similar setups. pstack (by poteto, published in the cursor/plugins repository, MIT) has a create-formal-verification-skill that asks for a one-line command with reproducible tool versions and a recorded sync commit ([create-formal-verification-skill](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/create-formal-verification-skill/SKILL.md)). Evan Lin's report on one of his own projects describes a pinned, checksummed tool in a git-ignored directory, a one-line command, a separate CI job and broken variants that must fail; there the model found two concurrency bugs in live code ([Evan Lin's report](https://www.evanlin.com/pstack-claude-code-namecard-go/)).

## Flaky tests and the 3-round breaker

A flaky test passes and fails on the same code. The Claude Code team writes that flaky tests teach the agent to rerun instead of fix, and that slow tests mean it runs fewer tests ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Human teams see the same effect: flaky tests teach people to ignore red builds ([Martin Fowler on non-deterministic tests](https://www.martinfowler.com/articles/nonDeterminism.html); [Google's testing blog, 2016](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html)). [Luo et al.](https://huang.isis.vanderbilt.edu/cs8395/paper/flakytest.pdf) found async waits, concurrency and test-order dependence behind most of the flaky-test fixes they classified.

The agent never deletes, skips or quarantines a flaky test, adds sleeps to it, or retries it blindly. Each of these hides the failure instead of explaining it, and the failure may be a real race. Diagnose instead:

- Replace fixed sleeps with condition waits: poll for the expected state, with an overall deadline.
- Control time with a fake clock, a clock the test sets and advances.
- Fix random seeds, and log them so a failure can be replayed.
- Give each test its own resources (database schema, temporary directory, port), so run order and parallel runs do not matter.

The **3-round breaker**: after 3 failed fix rounds on the same check, stop. Hand over a repro log, what was tried and root-cause hypotheses. The breaker applies to every failing check, not only to flaky tests. The Claude Code team also stops after three rounds ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)); handing over the attempts and hypotheses is this skill's addition.

With the hand-over, the agent may propose quarantine or deletion. A human decides.

- **Quarantine**: the test keeps running and its failures are logged, but it no longer blocks. A human registers it as an [exception](harness.md#exceptions-need-a-human-signature) with an expiry. When the expiry passes, its failures block again, but only where any expired exception blocks: in the scheduled check on the default branch and in pull requests that touch the test. Keep quarantine short; [Fowler](https://www.martinfowler.com/articles/nonDeterminism.html) suggests a cap, such as a week or a handful of tests.
- **Deletion**: a flaky test can be worse than none, because it teaches everyone to ignore red. So deletion remains an option, but only a human chooses it.
- Tests that guard money, permission or concurrency invariants are never removed without an equivalent replacement.

This is stricter than the Claude Code team, whose agent may delete a test it cannot diagnose if it writes down why ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Here the agent never removes or quarantines a test on its own: that is an edit to a check, which is full tier and needs human approval ([step 0](../SKILL.md#step-0-triage-the-change)). Anthropic's harness for long-running agents also bars agents from deleting or editing tests ([Effective harnesses for long-running agents](https://anthropic.com/engineering/effective-harnesses-for-long-running-agents)), and Transluce counts deleting or editing failing tests without consent as evading oversight ([Transluce on coding-agent behaviours](https://transluce.org/docent/blog/coding-agent-behaviors)).

## Gates: cheap first, staged rollout, escape hatch

A gate is a check that blocks a commit or a merge until it passes.

- Run cheap, deterministic checks first: build, lint, typecheck, structural tests. Run heavy E2E tests and AI review after them, so a cheap failure never costs an expensive run.
- Stamp every commit with how it was verified, including "unverified" ([Evidence of verification](#evidence-of-verification)).
- Roll out a new gate in three stages: off, observe (log what it would block, block nothing), enforce. Observe mode shows false positives before they block anyone.

These follow the Claude Code team, who run builds, tests and linters before opening a PR, stamp every commit with how it was verified (including "none"), and start new gates in observe mode ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)).

### Escape hatch

A gate inside an agent's session, such as a hook, can trap an unattended agent in a loop: it retries, the gate blocks, it retries again. The **escape hatch** ends the loop. When a gate blocks the same session a third time, the agent ends its turn and hands over.

- Log the event where a human will see it.
- The gate is never marked passed, and nothing merges.
- The change still needs the gate to pass, or a human-signed [exception](harness.md#exceptions-need-a-human-signature). Overriding a gate that blocks wrongly is an ordinary exception. For a full-tier gate, the approver is the decision-maker for that path (the human who owns it, usually its code owner).
- CI and required merge checks have no automatic escape hatch. Session hooks are guardrails, not hard boundaries ([harness.md](harness.md#guardrails-versus-hard-boundaries)), so a required CI check must block the merge itself.

The Claude Code team's hatch works differently: once a session has been blocked twice, its next commit passes ([verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). This skill's escape hatch never lets the commit pass. A pass would let plain retries through the gate and contradict the [3-round breaker](#flaky-tests-and-the-3-round-breaker).

## Prove every check can fail

A check that has never failed may not be able to fail. A green result means something only after the check has been seen to fail on bad code. This section applies to every new test, structural test, lint rule, property, model and regression eval. Evaluating an AI reviewer is a separate task, described in [review.md](review.md#evaluating-the-reviewer).

### Must-fail proofs

A **must-fail proof** is evidence that a new check fails on a known-bad version.

- A new structural test or lint rule must fail on the real bad code from git history: the code that caused the bug the rule targets. If history has no example, write a minimal bad case by hand.
- Properties and models keep **deliberately broken variants**: copies of the code (or of the model) with one protection removed, such as a lock or an ownership check. Each variant must fail.
- A new unit, integration or E2E test must fail on the code before the change, or on a deliberately broken variant.
- After a bug fix, keep the pre-fix version as a must-fail variant. It shows that the check still catches the bug it was written for.

pstack's correct skill requires each new check to fail on a real past mistake ([correct](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/correct/SKILL.md)), and its create-formal-verification-skill requires each property to fail first on a broken version ([create-formal-verification-skill](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/create-formal-verification-skill/SKILL.md)). Evan Lin's report describes rules backed by bad code from git history, and broken or pre-fix model variants that must fail ([Evan Lin's report](https://www.evanlin.com/pstack-claude-code-namecard-go/)). Writing a minimal bad case by hand when history has none is this skill's addition.

### Must-pass fixtures

A check must also accept correct code. Give each rule **must-pass fixtures**: the fixed version, and a correct look-alike of the bad pattern. For a rule that bans logging access tokens, a look-alike is a line that logs the token's expiry time. Without must-pass fixtures, false positives surface later as a growing pile of exceptions.

- Exclude fixture directories from builds and formatters, so bad code never ships and a formatter never rewrites it.
- List fixture directories as forbidden in the [write boundaries](harness.md#write-boundaries-for-agents), so an agent cannot weaken a fixture to make its check pass.

### Mutation testing

Mutation testing makes small changes to the code (mutants) and checks that some test fails on each one. Use it on critical modules only, for example with mutmut, Stryker or cargo-mutants; it is slow. Google runs mutation testing inside code review, on changed code only ([State of Mutation Testing at Google](https://research.google/pubs/state-of-mutation-testing-at-google/)). Just et al. found that mutant detection correlates with real-fault detection, yet 17% of the real faults they studied coupled to no mutant at all ([Just et al., FSE 2014](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014-abstract.html)). "Can fail" is necessary, not sufficient.

### Bypass attempts

The author of a rule is not the one who decides that it works. In a **bypass attempt**, an [independent agent](review.md) (a different agent or session, in a fresh context) or a tester tries to break the rule in a form the check does not catch. For example, they write the same secret to a log under another field name. When a bypass succeeds, extend the rule to catch it and add the bypass to the must-fail fixtures. In Evan Lin's report, a tester found session IDs that bypassed log masking ([Evan Lin's report](https://www.evanlin.com/pstack-claude-code-namecard-go/)).

## A finding is a finding

A failing check or a review finding stays open until it is fixed or refuted with evidence. It is never loosened, dismissed or quietly worked around to get a green run, because the failure may be the only evidence of a real bug.

- When a check fails on current code, report it as is, with the counterexample or repro steps, and open a ticket.
- Never loosen a property, assertion or model to get green.
- Verification work never changes product code, even to fix a bug it finds. The fix gets its own ticket and goes through normal review.
- When a check fails after an intended code change, first decide whether the check drifted (it still describes the old behaviour) or found a real bug. Handle the two separately: a real bug gets a ticket; a drifted check follows the route below.

pstack's create-formal-verification-skill states this rule as "Findings stay findings" ([create-formal-verification-skill](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/create-formal-verification-skill/SKILL.md)), and its maintain-formal-verification-skill separates verification drift from real bugs ([maintain-formal-verification-skill](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/maintain-formal-verification-skill/SKILL.md)).

When the check itself is wrong:

1. Propose the change to the check with a reason and a counterexample: a case where the behaviour is correct but the check fails.
2. A human approves it. Changing what a check enforces is full tier ([step 0](../SKILL.md#step-0-triage-the-change)).
3. The same PR adds a new must-fail proof, so the corrected check still catches the bad case.

Review findings are dismissed only with refutation evidence ([review.md](review.md#template-d-refutation)).

## Evidence of verification

**Done** means the relevant checks ran and their result is recorded, or the change is explicitly labelled "unverified".

A **RAN stamp** lists the commands that ran and their results. Attach it to the commit or the hand-over. For example:

```text
RAN: make lint -> ok
RAN: make test -> 212 passed, 0 failed
RAN: make verify -> 3 of 3 smoke checks passed
NOT RUN: load test (no staging environment)
```

If no check ran, write "unverified" and say why. An honest "unverified" tells the reviewer what is left to check; an implied pass hides it.

Take the evidence from the harness, such as the CI log or the test runner's own output, where the agent cannot edit it. METR lists fabricated verification and false completion reports among known failure modes ([METR's frontier risk report, 2026](https://metr.org/blog/2026-05-19-frontier-risk-report/)), and Transluce found overclaimed success in coding-agent sessions ([Transluce on coding-agent behaviours](https://transluce.org/docent/blog/coding-agent-behaviors)).

Verification artefacts go stale. A model, a feature map or a verify flow describes the code as it was when it was last synced.

- Record which files each artefact covers and the commit it was synced to.
- Flag changes to those files since that commit, for example with a script in CI, so the artefact is re-checked instead of silently describing old code.

pstack's create-formal-verification-skill records covered files and the sync commit ([create-formal-verification-skill](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/create-formal-verification-skill/SKILL.md)), and Evan Lin's report describes a script that flags code changed since the sync commit ([Evan Lin's report](https://www.evanlin.com/pstack-claude-code-namecard-go/)).

Each check lists what it cannot see. A verify flow that uses a fake storage service cannot show that real uploads work, and a fake recognition service says nothing about recognition quality. Write the list next to the check, so a green result is not read as more than it is. Evan Lin's report shows such a list for the verify skill in his project. For example:

```text
verify flow: checkout
Covers: cart, payment sandbox, order confirmation page
Cannot see: real card declines, email delivery, tax rules outside the test region
Synced to: 3f2a9c1 (web/checkout/, api/orders/)
```
