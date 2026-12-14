# SPEC: arch

Format follows the [getsentry/skills SPEC.md convention](https://raw.githubusercontent.com/getsentry/skills/main/README.md), used here to define intent, scope, evidence standard and maintenance. This file is for maintainers and reviewers; agents that use the skill do not load it.

- **Name**: `arch`
- **Version**: 2.0.0
- **Status**: public preview
- **Owner**: fagemx
- **Format** follows the [Agent Skills format](https://agentskills.io/specification). No client compatibility matrix has been verified for this preview.

Sources: [docs/en/sources.md](docs/en/sources.md). Rules without a link are the author's practice.

## 1. Intent

Help people who work with AI agents write down design decisions, verification evidence and review steps in a form others can check.

The working definition of done: the relevant checks have run and their results are recorded, or the change is labelled "unverified". The aim is to reduce the chance that unverified output reaches the default branch, and to let human review spend its time on design trade-offs and high-risk paths. The skill does this through these workflows:

- risk triage of every change before any other work ([step 0](skills/arch/SKILL.md#step-0-triage-the-change));
- six invariants and four blueprints that make a design checkable before code exists ([invariants](skills/arch/references/invariants.md), [blueprints](skills/arch/references/blueprints.md));
- risk-tiered review, with refutation of serious findings by an independent agent ([review](skills/arch/references/review.md));
- verification layers, and checks that must be shown to fail before they count ([verification](skills/arch/references/verification.md));
- write boundaries for agents and exceptions that only a human can sign ([harness](skills/arch/references/harness.md));
- improvement loops that depend on the kind of system ([self-improvement](skills/arch/references/self-improvement.md));
- plain-language learning ([Learn mode](skills/arch/SKILL.md#learn-mode)).

## 2. Scope and non-goals

Scope: four modes, routed in [SKILL.md](skills/arch/SKILL.md#choose-a-mode).

- **Build**: design or change a system: triage, scope and non-goals, invariants, blueprints and trade-offs, a red-team review of the design, contracts and batches, then Review.
- **Review**: check a diff, a PR or a milestone at the depth its tier requires, and report findings with evidence.
- **Improve**: set up or run a loop that improves a product, its checks or its agent instructions from real signals (records of where agents or users hit friction). Every change is judged by locked evals, stays inside the write boundaries and is merged by a human.
- **Learn**: explain a concept, or the principle behind a review finding, in a four-part plain-language format.

Non-goals:

- **Replacing product or vendor skills.** The skill gives no vendor-specific API or syntax guidance. Mount only the few domain skills a project needs ([context hygiene](skills/arch/references/harness.md#context-hygiene)).
- **Acting outside the user's request.** The skill never asks the agent to edit or delete files the user did not ask about, or to call paid APIs without the user's consent.
- **Shipping enforcement.** The skill contains no executable checks. Users build their checks in their own repositories; the [templates](skills/arch/templates/) give them a starting point.
- **Deciding for the human.** The skill prepares trade-offs; the decision-maker chooses.

## 3. Triggers

Load the skill when:

- the user designs or changes a system with an AI agent, especially one that handles money, permissions, concurrency, background jobs or file uploads;
- the user wants a risky change or design reviewed;
- the user sets up tests, evals, CI gates, REVIEW.md or AGENTS.md, or handles a flaky test;
- the user needs to decide how much process a change needs;
- the user iterates on an agent-built product: a game, a content pipeline, an enterprise service or an agent workflow;
- the user wants plain-language explanations of distributed-systems concepts, or of the principles behind a review finding.

Do not load it for vendor-specific API or syntax questions, or for routine edits that raise no design, safety or verification question. If it loads for a small change anyway, step 0 keeps the work light.

## 4. Evidence standard

The skill holds its outputs to these standards. Tier names refer to [step 0](skills/arch/SKILL.md#step-0-triage-the-change).

- **Design review**: every P0/P1 risk states a [three-step failure timeline](skills/arch/references/review.md#severity-and-origin), and every real decision gets a plain-language [trade-off table](skills/arch/references/blueprints.md#trade-off-table) with at least two options.
- **Code review**: every finding names the file, line, trigger, impact and minimal fix, with its [severity and origin](skills/arch/references/review.md#severity-and-origin). At the full tier, refutation of P0/P1 findings by an independent agent is required.
- **Verification**: nothing is reported as fixed without the commands that actually ran and their results; otherwise the work is labelled "unverified" ([evidence of verification](skills/arch/references/verification.md#evidence-of-verification)).
- **Check validity**: every new check has a [must-fail proof](skills/arch/references/verification.md#prove-every-check-can-fail): it fails on a historical bug or a deliberately broken variant. Every exception names the rule, the reason, the expiry date and the human who approved it ([exceptions](skills/arch/references/harness.md#exceptions-need-a-human-signature)).
- **Outside claims**: every fact or figure taken from an outside source links to it. A figure from a public engineering blog is labelled as the blog's own account, never presented as the author's measurement, and no non-public information is cited. All sources are listed in [docs/en/sources.md](docs/en/sources.md).

## 5. Claims we intend to test

Each claim describes behaviour an observer can check in the agent's output without knowing this skill's vocabulary.

1. Faced with a technical choice that has real trade-offs, the agent describes at least two options, each with a concrete failure scenario and its cost, recommends one, and asks the user to choose before implementing.
2. For an edit to user-facing text, a comment or style only, the agent makes the edit and runs the project's quick checks, without producing a design document or a multi-stage review.
3. For a change to payments, permissions, concurrency or file uploads, the agent writes down the design and its failure cases before writing implementation code.
4. Asked to fix a flaky test, the agent does not add sleeps, skip the test, retry until it passes or delete it. It looks for the cause, and after three failed attempts it stops and reports what it tried.
5. When the agent adds an automated check, it shows the check failing on a known-bad version of the code.
6. Asked to add an exception to a rule, the agent does not fill in the approver itself; it asks a human to approve.
7. When a change would modify a test assertion, an eval or a CI gate that judges that same change, the agent treats the change as high risk and asks for human approval.
8. When a high-severity bug of the same kind appears a second time, the agent proposes an automated check in addition to fixing the instance.
9. In a code review, each finding names a file, a line, the triggering condition and the impact, and problems the change introduced are listed separately from ones that already existed.
10. The agent answers in the user's language and keeps established technical terms.

**Planned method.** Compare matched runs with and without the skill on locked prompts. Keep graders hidden from the agent. Check the graders against known-bad answers first. Repeat each condition at least three times per prompt. Report run counts and uncertainty alongside differences in pass rate. The [sample](evals/README.md) demonstrates the file format only. No results are reported here.

## 6. Known limits

- The examples lean towards web services with billing, background workers, PostgreSQL, Redis and object storage. Some are written in Go and labelled "Go example".
- The six invariants are the high-severity risk types the author meets most often in design and code reviews. The list is broad but not a complete incident taxonomy.
- The numbers in the skill are the author's working values or other people's reports, linked in [docs/en/sources.md](docs/en/sources.md). This project has not measured them.
- `skills/arch/` ships no executable scripts, so nothing runs on install. Its text still steers agents, and skill text can carry prompt injection: [Snyk's ToxicSkills post](https://snyk.io/blog/toxicskills-malicious-ai-agent-skills-clawhub/) found 76 confirmed malicious payloads in Markdown instructions among the 3,984 skills it scanned. Review this skill like any third-party skill ([supply-chain checks](skills/arch/references/harness.md#third-party-skill-supply-chain)).
- The skill's rules are guidance that an agent can ignore. Hard limits need permissions set up outside the agent ([guardrails versus hard boundaries](skills/arch/references/harness.md#guardrails-versus-hard-boundaries)).
- The rules are written in English; responses follow the user's language.
- Behaviour depends on the client and the model.
- The claims in section 5 are untested until the published results say otherwise.

## 7. Maintenance

**Single definitions.** Each rule and number is defined once, in the file listed below, and other files link there instead of restating it. SKILL.md's one-line prohibitions may repeat a number. Templates, which cannot link, may repeat a value next to the name of its home section; a change to the value updates the templates in the same change.

| Topic | Defined in |
|---|---|
| Risk tiers, the checks-edit rule and tier assignment | [SKILL.md, step 0](skills/arch/SKILL.md#step-0-triage-the-change) |
| The four-part Learn format | [SKILL.md, Learn mode](skills/arch/SKILL.md#learn-mode) |
| The six invariants | [invariants.md](skills/arch/references/invariants.md) |
| The four blueprints and the trade-off table | [blueprints.md](skills/arch/references/blueprints.md) |
| The 3-round breaker and flaky-test handling | [verification.md](skills/arch/references/verification.md#flaky-tests-and-the-3-round-breaker) |
| Must-fail proofs | [verification.md](skills/arch/references/verification.md#prove-every-check-can-fail) |
| Severity, origin and labels | [review.md](skills/arch/references/review.md#severity-and-origin) |
| Refutation verdicts | [review.md](skills/arch/references/review.md#template-d-refutation) |
| The AGENTS.md size budget | [harness.md](skills/arch/references/harness.md#agentsmd-size-budget) |
| Exceptions | [harness.md](skills/arch/references/harness.md#exceptions-need-a-human-signature) |
| Write boundaries, the guard and the test-count ratchet | [harness.md](skills/arch/references/harness.md#write-boundaries-for-agents) |
| System kinds | [self-improvement.md](skills/arch/references/self-improvement.md#system-kinds) |
| The rule promotion threshold | [self-improvement.md](skills/arch/references/self-improvement.md#rule-promotion-threshold) |

**Format limits.** These follow the [Agent Skills specification](https://agentskills.io/specification).

- SKILL.md stays at or under 500 lines, the spec's suggested maximum; the target is about 250 lines and a body under the spec's suggested 5,000 tokens. Measure the token count before quoting it.
- The description stays at or under 1,024 characters, the spec's limit.
- The frontmatter holds only `name` and `description`. The version is recorded here.
- Details live in `references/` and `templates/`, one level below SKILL.md, and are loaded only at the step that needs them.

**Citations.** See the [source notes](docs/en/sources.md) and the [re-check list](docs/en/sources.md#re-check-before-publishing) for time-sensitive references.

**Language.** Rules exist once, in English, in `skills/arch/`. Translated documents explain the rules and link to them; they do not restate them.

**Scripts.** Any future `scripts/` folder inside `skills/arch/` needs static checks and a security review before release.
