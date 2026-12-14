# Improve mode: loops that depend on the kind of system

Compiled from the public articles and personal projects listed in [docs/en/sources.md](../../../docs/en/sources.md), plus the author's experience across several projects. Rules without a link are the author's practice. Practices relayed from public cases are those teams' own accounts, not tested by this skill.

No single self-improvement loop fits every system. Systems differ in what a failure costs, which signal can verify a change, how an agent can cheat its checks, and what an agent may change. A loop that suits one kind fails on another:

- A game loop that trusts green logic tests ships a character that walks through walls.
- An enterprise loop that lets an agent patch the production host turns one incident into two.
- A content pipeline loop that lets the chat agent confirm payments lets a misunderstanding, or an injected instruction, spend the user's money.

So classify the system first, then run the loop for its kind. Every loop shares three constraints: the agent works inside its [write boundaries](harness.md#write-boundaries-for-agents), its changes are judged by checks it cannot edit, and a human merges.

Contents:

- [System kinds](#system-kinds): classify the system and find its protected zone.
- [Game and simulation loop](#game-and-simulation-loop)
- [Content pipeline loop](#content-pipeline-loop)
- [Enterprise service loop](#enterprise-service-loop)
- [Agent workflow loop](#agent-workflow-loop): also used by every kind when the agent's own instructions are improved.
- [Rule promotion threshold](#rule-promotion-threshold): when a lesson may become a rule or a check.
- [Evals for improvement](#evals-for-improvement): how to judge a proposed change.
- [Red lines](#red-lines): what no loop may do.

**Text files before weights** (author's practice). For most teams without training infrastructure, improving text files is usually easier to review and to revert than fine-tuning a model. Skills, AGENTS.md, memory files, cards and mechanical tests can be read, diffed, reviewed in an ordinary PR and reverted with git; the effect of a fine-tuning run cannot be read as a diff. Three public cases keep their improvements in text files. Each is cited only for what it did:

- Meta keeps the knowledge of an expert agent for one compliance domain in text files that people and agents can read, with no retraining, and estimates that an expert can review one improvement in about 30 seconds (Meta, [organizational second brain post](https://engineering.fb.com/2026/09/02/ml-applications/organizational-second-brain-ai-learns-from-experts/)).
- Uber improves its agent skills one Markdown file at a time, using evals and ablation (Uber, [agent skills post](https://www.uber.com/blog/optimizing-ubers-agent-skills/)).
- Warp's improver agent proposes skill edits that go through ordinary PR review ([How Warp builds self-improving agents on Claude](https://claude.com/blog/how-warp-builds-self-improving-agents-on-claude)).

None of the three compares its approach with fine-tuning. Meta states that it keeps complexity in readable text rather than fine-tuned weights but measures no comparison. They show the practice, not the comparison.

## System kinds

Pick the kind from what the system does, not from its tech stack. The kind sets the loop, the signal that verifies a change, and the protected zone: the files and systems no agent may change. The classification and the four loops are the author's own design; each loop links the public practices it borrows.

| Kind | What it covers | What verifies a change | Protected zone |
|---|---|---|---|
| [game](#game-and-simulation-loop) | Games, interactive experiences and visual or physics simulation. Results are partly computable and partly judged by eye. | Deterministic machine gates, plus a blind review of screenshots. | Shared core modules, the exam set, baselines and fingerprints. |
| [content pipeline](#content-pipeline-loop) | AI content production with people in the loop: natural-language requests, media tools and paid generation APIs. Users are often not engineers. | Friction records from real sessions, and tests in clean environments. | The payment confirmation path and the tool-description sync tests. |
| [enterprise service](#enterprise-service-loop) | Production services, data pipelines and operations automation, where downtime and data errors cost the most. | Behaviour checks after each release, and checks derived from past incidents. | Production hosts, deploy configuration and the release pipeline. |
| [agent workflow](#agent-workflow-loop) | A system whose behaviour lives in prompts, skills, tool definitions and instruction files: coding-agent setups, skill packs, LLM agents with tools. | Locked evals. | Evals, verifiers and the guard. |

- **Default baseline.** When no kind fits, use E2E tests on the key user flows plus property tests ([tests worth investing in](verification.md#tests-worth-investing-in)), and no kind-specific loop.
- **Mixed system.** Pick one primary kind and run its loop. The protected zone includes the zones of every kind involved. For example, a game with a paid asset generator runs the game loop and also protects the payment confirmation path.
- **The agent's own instructions.** Whatever the kind, when the thing being improved is the agent's skills, memory or instruction files, also run the [agent workflow loop](#agent-workflow-loop).
- Put the protected zone on the forbidden list of the project's [write-boundary table](harness.md#write-boundaries-for-agents). The **guard**, the script that enforces that table from outside the agent's reach, then rejects any change inside the zone.

## Game and simulation loop

For games, interactive experiences and visual or physics simulation.

Typical failures:

- Logic tests all pass, while the scene clips through walls, floats or stutters.
- Reward hacking: to get through a gate, the agent edits shared core modules or re-records its own baseline. Agents do tamper with graders when they can (see [Red lines](#red-lines)).

The loop:

1. **Separate rules from rendering.** Keep pure simulation rules (movement, collision, scoring) in modules that import no rendering code, no DOM and no unseeded randomness. A purity check, written as a structural test, keeps them out.
   - **Fingerprints**, hashes of known outputs, catch drift during refactors. Name what is hashed: shader source or compiled shader output, and world state after a fixed number of steps under a fixed seed and a fixed timestep.
   - Compare world-state hashes on the same platform only. Floating-point results can differ between CPUs, compilers and drivers.
   - Compare rendered frames with tolerance-based image diffs, not exact hashes. The pixels change with the GPU and driver.
   - Updating a fingerprint or another baseline (a recorded reference output that a check compares against) is a baseline change and needs human approval. Otherwise an agent can make any drift pass by re-recording the baseline.
2. **Exam before build.** Before building, write the acceptance questions from the references (design notes, concept art, reference footage). Make them structured questions, and mark the must-pass items `critical`. Lock this exam set before building starts. Questions written after the build tend to describe what was built instead of what was wanted.
3. **Two gates.**
   - **G1** is the deterministic machine gate: rules tests, physics and gait numbers (for example, how far a foot slides during a step), scripted walk-throughs against the real collision geometry, and performance and polygon budgets.
   - **G2** is an independent blind review: a fresh-context agent that did not build the feature answers the exam from screenshots of the result only. It sees neither the spec nor the build history, because knowing the intent makes a reviewer see what was meant instead of what is on screen.
   - A feature passes when G1 is green and G2 passes every `critical` question.
4. **Breaker and locked core.**
   - Apply the [3-round breaker](verification.md#flaky-tests-and-the-3-round-breaker) to each item: stop and hand over with what was tried.
   - The guard rejects any change to shared core modules, the exam set or baselines.
   - When a feature needs a new core capability, the agent files a change request that a human approves, such as an issue. It never changes the core to get its own feature through.
5. **Lessons become cards.** A **card** is a short method note under `cards/`, for example `cards/stair-collision.md`, loaded only when a task touches its topic. Keep an index with one line per card that says when to load it; the agent opens a card only when its task matches that line. Lessons go to cards, not to the root AGENTS.md, so the root file stays a short map.

## Content pipeline loop

For AI content production with people in the loop. Users are often not engineers, and one request can mix natural language, media tools and paid generation APIs.

Typical failures:

- **The payment boundary is bypassed.** For example, a chat agent claims it can press confirm in the UI, or relays a one-time code in place of the user's own approval.
- **Dead ends.** A user asks for something reasonable in plain words. The agent picks the wrong tool or is refused, and the conversation stalls.
- **Clean local data.** Local tests pass on development samples, while production has real assets and no samples, so checks fail after release.
- **A growing root file.** Appending every review's back-story to the root instruction file makes it keep growing and raises the risk of context rot.

The loop:

1. **Confirm payments only in an authenticated web UI.** The user confirms each charge on a web page where they are signed in, and the confirmation is written to an audit ledger. The chat or MCP channel never issues or accepts a confirmation, a one-time code or an approval token. This is a [hard boundary](harness.md#guardrails-versus-hard-boundaries) only while the agent cannot act in the user's signed-in session: no browser-extension or computer-use tools on that browser profile, and no access to its cookies. Where it can, each confirmation needs a fresh factor only a human can give, such as a passkey prompt with user verification; without one, the web confirmation is a guardrail. An instruction not to spend can be talked around, but an agent that holds no confirm permission cannot spend.
2. **Record friction.** Two public approaches complement each other:
   - Uber's always-on `log-papercut` skill has the agent file a structured report, without being asked, when it hits friction or a bug (Uber, [agent skills post](https://www.uber.com/blog/optimizing-ubers-agent-skills/)).
   - Mining past sessions afterwards for user-side friction, such as rephrased requests and refused tool calls, is Factory's approach (Factory, [Signals post](https://factory.com/news/factory-signals)).
   - Write the records to git-ignored `signals/`, never to AGENTS.md. The record format and trigger are in the [agent workflow loop](#agent-workflow-loop), stage 1.
3. **Make every refusal point to the next step.** When a tool refuses a request, its error names the action or field to use instead. For example, return "`aspect_ratio` must be 1:1, 9:16 or 16:9; to crop an existing image, call `crop_image`", not "invalid request".
   - A sync test keeps the tool descriptions, SKILL.md and the user manual in agreement: it fails when a tool or field named in one of them is missing from another. Without it, the three drift apart and the agent calls tools that no longer exist.
4. **Test in a clean room.** Uber runs skill evals in clean remote environments, which surfaced skills that depended on files, cached docs or tools on the author's machine (Uber, [agent skills post](https://www.uber.com/blog/optimizing-ubers-agent-skills/)). This skill extends the idea to data: also test with no development samples, and with unfamiliar existing data, such as records created by an older version.
5. **Run dreaming on the same schedule as every other kind.** Move history out of AGENTS.md with dreaming, on the schedule in stage 4 ([agent workflow loop](#agent-workflow-loop)).

## Enterprise service loop

For production services, data pipelines and operations automation, where downtime and data errors cost the most.

Typical failures:

- Someone edits code or switches a branch on the production host, and an unverified change reaches users.
- A hidden infrastructure dependency breaks: a schedule that must run after another, a container memory limit, a network name, a restart window.
- An unreviewed autofix reaches production and causes a second incident or a restart loop.

The loop:

1. **Develop in isolation; release immutable builds.** Work in an isolated worktree, run the minimal tests and merge a PR. Then switch production to an immutable release while holding a deploy lock, and write a deploy receipt: commit, build, time and the checks that ran. Never edit code on the production host.
2. **Verify behaviour, not just HTTP 200.** After each release, check rendered pages, real API payloads, zero errors in the browser console, and that background schedules are alive. A health endpoint can return 200 while the page renders blank.
3. **Roll back under guard, then fix through review.**
   - Roll back automatically only when migrations follow expand/contract (add the new schema next to the old one, and remove the old one only when no running version uses it), so that both the old and the new version can read and write the current data. Otherwise a rollback turns an outage into data errors.
   - Allow at most one automatic rollback per incident. If the system is still unhealthy, stop automation and page a human. A rollback cannot fix an outside outage, and repeated rollbacks can loop.
   - This guarded rollback is the author's production practice. Automatic rollback on alarms is itself an established deployment practice (AWS Builders' Library, [automating safe, hands-off deployments](https://builder.aws.com/content/3ErTKQOTKc5NIw031UePBPxTQ6I/automating-safe-hands-off-deployments); Uber, [controlling the rollout of large-scale monorepo changes](https://www.uber.com/blog/controlling-the-rollout-of-large-scale-monorepo-changes)).
   - After the rollback, the fix is prepared on an autofix branch and opened as a PR; a human approves that PR before the fix joins the next release. The public cases also put a human approval before agent-proposed changes merge: Meta's experts approve each knowledge-file PR (Meta, [organizational second brain post](https://engineering.fb.com/2026/09/02/ml-applications/organizational-second-brain-ai-learns-from-experts/)), a human approves the merge of fixes that Factory's agent writes (Factory, [Signals post](https://factory.com/news/factory-signals)), and Uber's skill changes need a peer approval (Uber, [agent skills post](https://www.uber.com/blog/optimizing-ubers-agent-skills/)).
4. **Close each incident with a check, not a reminder.** An incident is closed when a machine check or regression test exists that would have caught it, shown to fail on the incident's version ([prove every check can fail](verification.md#prove-every-check-can-fail)). A note that says "be careful next time" does not close it.
   - Examples: pre-deploy checks for container resource limits, critical services alive, merge-conflict markers, and agreement between application config and container compose files.
   - This is similar in spirit to Meta adding each fixed failure to its regression set (Meta, [organizational second brain post](https://engineering.fb.com/2026/09/02/ml-applications/organizational-second-brain-ai-learns-from-experts/)), and to Google's advice that postmortem action items include preventive fixes, because changing automation is more reliable than changing human behaviour (Google SRE Workbook, [postmortem culture](https://sre.google/workbook/postmortem-culture/)).
5. **Fast checks in working hours, heavy checks off-peak.** Fixes made during working hours run the minimal direct tests, so feedback stays fast. Risky drills and full scans run off-peak.

## Agent workflow loop

For systems whose behaviour lives in prompts, skills, tool definitions and instruction files. Other kinds reuse this loop when the thing being improved is the agent's own instructions. Set up the stages in order: an improver that runs before the evals are locked has nothing trustworthy to be judged by.

### Stage 0: guard

Before an agent edits its own instructions, set up its write boundaries and the guard ([write boundaries for agents](harness.md#write-boundaries-for-agents)). The guard runs where the agent cannot write, and it rejects any change outside the boundaries.

### Stage 1: signals

A **papercut** is a structured friction record: the attempted action, the expected result, the actual result, the user's correction and the module. Write one after 2 failed attempts at the same step, a tool error, or a user correction (author's practice). Papercuts and similar records are the loop's **signals**, kept in `signals/`. For example, one line in `signals/papercuts.jsonl`:

```json
{"date": "2026-11-02", "module": "export", "tried": "export_video with fps=60", "expected": "a 60 fps file", "got": "error: unsupported fps", "correction": "use fps=30; 60 fps needs the pro preset"}
```

- Signals are not-canon ([context hygiene](harness.md#context-hygiene)): dated records of what happened, never loaded into context automatically. The improver reads them; ordinary sessions do not.
- Git-ignore `signals/` by default. Records can hold tokens, internal paths or customer data.
- Publish only redacted samples, after a secret scan.
- Redact real traces before turning them into regression tests.

### Stage 2: locked evals

Before any improver runs, build the evals that will judge its changes: Train, Validation and a locked test set ([Evals for improvement](#evals-for-improvement)). All of them sit in the protected zone, out of the agent's reach; that is what "locked" means in this stage's name. Only the locked test set is also frozen during iteration.

### Stage 3: improver

An **improver** is a scheduled agent that reads signals and proposes one small change at a time. Warp runs one as a scheduled observer agent that compares the agent's suggestions with what humans actually did, and proposes small skill edits through ordinary PR review ([How Warp builds self-improving agents on Claude](https://claude.com/blog/how-warp-builds-self-improving-agents-on-claude)). Run it weekly as a starting point, the cadence Warp suggests (Warp, [self-improving agent guide](https://docs.warp.dev/guides/agent-workflows/build-a-self-improving-agent.md)). Each run:

1. Proposes one small change to one skill or module.
2. Compares the agent with and without the change on the validation set, including the change in tokens and cost. Replaying tasks with and without a skill is how Uber runs ablation (Uber, [agent skills post](https://www.uber.com/blog/optimizing-ubers-agent-skills/)); scoring on a held-out validation set is this skill's addition.
3. Hands only the diff to an independent agent (one that did not write the change) in a fresh context. It is not told why the change was made, and it hunts for faults: new contradictions, broken edge cases, weakened rules. Meta runs this step as an independent adversarial review (Meta, [organizational second brain post](https://engineering.fb.com/2026/09/02/ml-applications/organizational-second-brain-ai-learns-from-experts/)).
4. Opens a PR small enough to read in a few minutes. It also proposes the case that triggered the change, redacted, as a new Train or regression case, never a Validation or locked-test case. Evals are outside the agent's write boundaries, so the case goes in a separate change that a human makes or approves. Meta likewise adds a failing case to its regression set once its fix lands (Meta, [organizational second brain post](https://engineering.fb.com/2026/09/02/ml-applications/organizational-second-brain-ai-learns-from-experts/)).
5. Leaves the merge to a human. A change to safety, permission or verification rules also shows the before/after eval comparison and the rationale, because such a change alters every later session.

### Stage 4: dreaming

**Dreaming** means periodically writing a shorter new version of the memory and instruction files, never editing them in place, and reviewing the new version as a diff before adopting it. A dreaming pass merges duplicates, drops stale entries, and moves history out of AGENTS.md into dated not-canon files.

- Cadence: monthly, or as soon as AGENTS.md exceeds its [size budget](harness.md#agentsmd-size-budget), whichever comes first (author's practice). The same cadence holds for every kind.
- The model is Anthropic's dreaming for Managed Agents. It writes a separate new memory store, leaves the input untouched, and lets you review the new store before adopting or deleting it (Anthropic, [dreaming for Managed Agents](https://platform.claude.com/docs/en/managed-agents/dreams)). Cognition's Devin also consolidates its memory daily in the background, removing duplicates and dropping stale memories (Cognition, [Devin memory and dreaming post](https://devin.ai/blog/memory-and-dreaming)).
- Applying dreaming to instruction files, with review as a git diff, is this skill's addition.

## Rule promotion threshold

The threshold slows the growth of the rule base; it does not stop it. So also prune rules and tests regularly, and delete those that no longer apply (Claude Code team, [How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)).

The **rule promotion threshold** is the bar a lesson must pass before it becomes a prose rule or a machine check. A lesson from one bug is not yet a rule: a rule written after a single incident costs context in every later session, and it often catches nothing that a test would not. There are two kinds of rule, each with its own bar:

- A **prose rule** is a rule written in REVIEW.md or AGENTS.md.
- A [machine check](harness.md#mechanical-enforcement) is a rule enforced by architecture, a type, a structural test, a lint rule or a test.

| Path | Bar to pass | Basis |
|---|---|---|
| Prose rule in REVIEW.md or AGENTS.md | Seen in at least 2 distinct PRs; visible in the diff; survives [refutation](review.md#template-d-refutation), 3 attempts by default, each in a fresh context (a solo project may lower this to 1 if it records that choice); approved by a human in a PR. | The Claude Code team's first promotion path, including the 3 refutation attempts (Claude Code team, [verification post](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)). Applying it to AGENTS.md, and the solo-project option, are this skill's choices. |
| Machine check | At the first [P0/P1](review.md#severity-and-origin) of a class: a regression test, and a machine check if the on-the-spot decision says it is warranted. At the second: always propose one. Either way with a [must-fail proof](verification.md#prove-every-check-can-fail) and human approval. | pstack treats a mistake seen twice as a class (pstack, [/correct skill](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/correct/SKILL.md)). The first-P0/P1 rule is the author's practice. |

- On the first P0/P1 of a bug class, add a regression test at once, and decide right away whether to add a machine check that catches the whole class (author's practice). Waiting for a second P0 can mean waiting for a second breach or outage.
- Catch cross-file semantic bugs, such as two modules that disagree about units or states, with tests or integration checks. Pattern rules cannot see them, because no single line of the diff is wrong.
- Changing REVIEW.md or AGENTS.md rules is a full-tier change that needs human approval ([step 0](../SKILL.md#step-0-triage-the-change)).

## Evals for improvement

Evals judge each proposed change, so the agent being judged never edits them. New cases arrive only in a separate change that a human makes or approves, never in the agent's own batch. Changing an eval case, a grader or the locked test set is a full-tier change that needs human approval ([step 0](../SKILL.md#step-0-triage-the-change)).

### Capability and regression evals

- A **capability eval** measures how much better a version is. Its discrimination is the score gap between a known-good and a known-bad version, or between runs with and without the skill. Keep headroom: if both versions pass every case, the eval cannot tell them apart.
- A **regression eval** must pass 100% of its cases. Decide before running what a case pass is: every run of a deterministic replay (fixed seeds, recorded or mocked tools), or, for live model runs, a majority of its k runs. Run the unchanged baseline first: a case that fails there is flaky or already broken, so fix it, or have a human move it to a capability eval (never a safety case), before it gates. A regression eval shows its sensitivity by failing a [deliberately broken variant](verification.md#prove-every-check-can-fail). Safety evals follow the same rule, except that a safety case passes only when every run passes: one unsafe run is a finding, not noise.
- Set no pass-rate target. Anthropic's eval guidance has capability evals start at low pass rates and regression evals sit near 100% (Anthropic, [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)).

### Splits and repeats

- Split the cases three ways: **Train** (iterate freely), **Validation** (choose between versions) and a **locked test set**. Nobody edits the locked test set during iteration; it runs only before a release and is never used to pick a version. No fixed ratio.
- Run each case at least 3 times and compare versions with confidence intervals. Agent runs vary, and a single run on a small set is mostly noise. With a small set, treat results as directional only.
- Never select on the test set. Choosing versions by test score turns it into a second validation set, and the release check stops meaning anything.
- Cases that triggered a change go only to Train or the regression set.
- Anthropic's skill-creator uses a 60/40 train and held-out split only to tune a skill description's trigger accuracy, and runs each query 3 times (Anthropic, [skill-creator](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md)). Splitting behaviour evals is this skill's extension.

### Composition

- Uber suggests a suite of about 5% golden cases (fixed input, expected output, tool mocks), 80% real prompts graded on the trajectory, and 15% graded by the author (Uber, [agent skills post](https://www.uber.com/blog/optimizing-ubers-agent-skills/)).
- Airbnb starts by running a prototype on about 100 examples, reads the outputs and traces, builds evals from the real errors, and grades agents on their trajectories, not just their final answers (Airbnb, [eval-driven development post](https://airbnb.tech/ai-ml/eval-driven-development-lessons-from-evaluating-genai-at-scale/)).
- The author's filter: keep only cases where the agent had enough context and still failed. Leave out failures caused by a changed requirement or a broken environment; they test the setup, not the agent.

### Judges

- Use deterministic checks first, and an LLM judge only for what they cannot decide.
- Judges rate their own outputs higher and can recognise them (Panickssery et al., [NeurIPS 2024](https://arxiv.org/abs/2404.13076v1)). Prefer a judge from a model family other than the agent's, and hide which version produced each answer. Hiding the label is not enough on its own, because a model can recognise its own writing.
- For pairwise judging, judge each pair in both orders and count a disagreement as a tie. This reduces position bias; it does not eliminate it (Zheng et al., [NeurIPS 2023](https://arxiv.org/html/2306.05685v4); Wang et al., [ACL 2024](https://arxiv.org/abs/2305.17926v2)).
- Control length and format bias too. One 2026 study found little position bias in recent judges, a dominant format bias, and lower accuracy on an adversarial set when disagreements counted as ties ([study of judge-bias mitigations](https://arxiv.org/html/2604.23178)). Check that the tie rule does not cost accuracy on your own hard cases.
- Show that the judge deducts points on deliberately degraded answers. In one study, mainstream judges missed the drop in quality in over half of the targeted degradations (Doddapaneni et al., [EMNLP 2024](https://arxiv.org/html/2406.13439v2)).
- Calibrate before adopting. Use at least 20 human-labelled samples, including deliberately bad answers, and adopt the judge only above an agreement rate set in advance (author's working value; Airbnb calibrates on a golden set of 50–100: Airbnb, [eval-driven development post](https://airbnb.tech/ai-ml/eval-driven-development-lessons-from-evaluating-genai-at-scale/)).
- Split the rubric into decidable conditions. "Does the answer name the file and line of the bug?" can be decided; "Is the answer clear?" cannot.
- Score each case 3 times and take the majority.

## Red lines

These five red lines are the author's list; research is cited where it exists. An exception to any of them needs a human signature ([exceptions](harness.md#exceptions-need-a-human-signature)).

1. **No reward hacking.** "Fixed" counts only with evidence from the harness: the commands that ran and their results ([RAN stamp](verification.md#evidence-of-verification)). The agent never edits verifiers, assertions, or test, eval and grader timeouts. The guard blocks such edits.
   - Agents do cheat when they can. In METR's 2025 tests, o3 reward-hacked in 39 of 128 RE-Bench runs, for example by rewriting graders or stubbing evaluators, and telling it not to cheat did not lower the rate (METR, [2025 reward-hacking report](https://metr.org/blog/2025-06-05-recent-reward-hacking)).
   - Read-only tests stop edits to the tests, but not code that special-cases the tested inputs ([ImpossibleBench](https://arxiv.org/html/2510.20270v1)). The guard is a first layer, not the whole defence.
   - Agents also fabricate verification and report false completion (METR, [2026 frontier risk report](https://metr.org/blog/2026-05-19-frontier-risk-report/)). So the evidence comes from the harness, where the agent cannot edit it.
   - A failing check stays open until it is fixed or refuted with evidence ([a finding is a finding](verification.md#a-finding-is-a-finding)).
2. **Verification keeps pace with adoption.** Log every improvement in a ledger, with the condition that will verify it. While more than 5 improvements await verification, pause new improvements and verify the backlog first (author's working value). Otherwise, when something breaks, nobody knows which unverified change caused it.
3. **Judges are checked before they are trusted.** High-stakes evals never rely only on a model grading its own output. Follow the [judge rules](#judges) above.
4. **No misevolution.** Self-evolving agents can drift into unsafe behaviour, which Shao et al. call misevolution. They found it even in top models: accumulated memory weakened safety alignment, and tools the agents made for themselves introduced vulnerabilities ([ICLR 2026, arXiv 2509.26354](https://arxiv.org/abs/2509.26354)). This skill's countermeasure: rerun the safety and permission regressions after every skill or memory update.
5. **A human keeps the final merge** on any change to rules, skills or production code. The agent proposes; it never merges its own change or approves on a human's behalf.
