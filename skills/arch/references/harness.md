# Harness: enforcement, boundaries and context

Compiled from the public articles listed in [docs/en/sources.md](../../../docs/en/sources.md), plus the author's own practice. Rules without a link are the author's practice. Practices relayed from other teams are their own accounts; this skill has not tested them.

The harness is everything around an agent that steers and checks its work: instruction files, [checks](verification.md) (any automated gate, from lint to a required review), permissions, and the scripts that enforce them. This file covers seven parts of it.

| Section | Read it when |
|---|---|
| [Mechanical enforcement](#mechanical-enforcement) | A rule keeps being broken, or Build mode reaches step 6. |
| [Exceptions need a human signature](#exceptions-need-a-human-signature) | Code has to break a rule in one place, or a gate blocks wrongly. |
| [Write boundaries for agents](#write-boundaries-for-agents) | An agent runs a batch of changes (Build mode, step 5) or an improvement loop (Improve mode). |
| [Context hygiene](#context-hygiene) | You write or trim AGENTS.md, sort docs, or choose skills. |
| [Guardrails versus hard boundaries](#guardrails-versus-hard-boundaries) | You need to know what actually stops an agent from overspending, crossing tenants or writing outside its folder. |
| [Third-party skill supply chain](#third-party-skill-supply-chain) | You install a skill, plugin or MCP server that you did not write. |
| [Governance depth by team size](#governance-depth-by-team-size) | You decide how much of this file your project needs. |

## Mechanical enforcement

Prose rules lose force as context grows. OpenAI reports that a large AGENTS.md crowds out context, loses focus, goes stale and is hard to check mechanically ([harness engineering post](https://openai.com/index/harness-engineering/)). Studies also report that models do worse when long or irrelevant context is added (see [Context hygiene](#context-hygiene)). So the rules that matter most should not depend on the agent remembering them.

A **machine check** is a rule enforced by architecture, a type, a structural test, a lint rule or a test. A [prose rule](self-improvement.md#rule-promotion-threshold) is a rule written in REVIEW.md or AGENTS.md. When a P0/P1 bug class (see [Severity and origin](review.md#severity-and-origin)) comes back, propose a machine check instead of more prose. [Rule promotion threshold](self-improvement.md#rule-promotion-threshold) sets when a check may be proposed and how that path differs from the one for prose rules.

### What to turn into checks

Turn a rule into a check when a violation is easy to detect in code and expensive to miss. Good first candidates:

- **Layer direction.** Imports go one way, for example `types → config → repository → service → api`, and a lower layer never imports a higher one. This is adapted from OpenAI's post, where custom linters and structural tests enforce fixed layer dependencies. It keeps [module boundaries](invariants.md#5-contracts-and-module-boundaries) from eroding one import at a time.
- **No second connection inside a transaction.** Inside a transaction scope, code uses only the transaction handle, never the outer connection pool. A second pool connection can deadlock under load ([invariant 3](invariants.md#3-concurrency-lock-order-and-idempotency)). Go example: no `s.db` inside `Transaction(func(tx ...) error { ... })`.
- **Sanitised 500 responses.** A 500 response never carries raw error text, which can leak SQL, file paths or secrets ([invariant 6](invariants.md#6-observability-and-recovery)). Go example: no `err.Error()` in a 500 response body.
- **No whole-row saves on shared tables.** A request handler never writes back a whole row on a table that background jobs also update, because that silently overwrites their changes (a lost update). Update only the changed columns, with a condition on the expected state. Go example with GORM: no `db.Save(&model)` in a PATCH handler for such a table.
- **Repository hygiene.** No hard-coded local absolute paths, no committed default secrets, and automatic checks of skill structure and frontmatter.

### Write error messages as fix instructions an agent can act on

A bare `FAIL: bad call in service.go` makes the agent guess. A message that names the rule, the place, the reason and the fix lets it repair the code in one step. OpenAI writes its linter messages to inject remediation instructions into the agent's context ([harness engineering post](https://openai.com/index/harness-engineering/)). OpenAI publishes no example; this one is this skill's:

```text
ARCH VIOLATION [NO_OUTER_DB_IN_TX] internal/orders/service.go:120
  Outer DB call s.repo.GetOrder(...) inside a transaction.
  WHY: it takes a second pool connection and can deadlock under load.
  FIX: use repo.GetOrderTx(tx, ...) and pass tx explicitly.
```

### What a check achieves, and what it does not

Once a check is required in CI, code with the known spellings of its bug class cannot merge without a signed [exception](#exceptions-need-a-human-signature). This holds only if nobody who can merge may bypass the check, the agent included ([hard boundaries](#guardrails-versus-hard-boundaries)). On GitHub, turn on "Do not allow bypassing the above settings" in branch protection, or use a ruleset with an empty bypass list, and give agents an account that is neither a repository admin nor on a bypass list, such as a GitHub App. With an admin's token, an agent can merge past, or switch off, every required check and code-owner review.

A pattern check still misses variants: a wrapper, an interface call or a rename can slip past it. So back each rule with:

- must-fail and must-pass fixtures and an independent bypass attempt ([Prove every check can fail](verification.md#prove-every-check-can-fail));
- a required status check in branch protection. A check script that runs only on a developer's machine does not stop a direct merge. AutoScout24, for example, makes the custom linter of its skills marketplace a required check on every pull request, so nothing merges until it passes, whoever approved ([AutoScout24's skills marketplace post](https://tech.autoscout24.com/blog/posts/designing-a-coding-agent-skills-marketplace/)).

Prefer fixes at the architecture or type level, which are much harder to slip past than a pattern check. For example, a transaction helper that passes only a `tx` handle into its callback makes the outer pool unreachable only when nothing in the callback's scope holds the pool, such as when repositories are built from the `tx` (a unit of work) and services keep no pool field. Otherwise the callback still reaches the pool through a closure or a receiver field such as `s.db`, so keep the structural test as well.

### Fix at the highest level that works

When a mistake class repeats, go down this list and stop at the first level that makes the mistake impossible or loud. The order follows the [/correct skill](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/correct/SKILL.md) of pstack, a personal project by poteto published in the cursor/plugins repository:

1. **Architecture.** One owner for each piece of state and one way to do each thing. Delete dead paths and old patterns the agent would copy.
2. **Types or interfaces.** Make the wrong use fail to compile.
3. **Lint rules or structural tests in CI**, with error messages that name the fix.
4. **Behaviour tests.**
5. **Documentation**, last, and only for judgement calls that no check can decide.

Subtract before you add: remove the test back door, the unused fallback branch or the string-matching shortcut before you write a new rule. Before you delete code, confirm that nothing calls it.

Keep a rule → check table in AGENTS.md, as /correct asks. List rules that have no check yet in a separate section, as judgement calls, so a reader can tell which rules are enforced. Evan Lin's project goes further and lists only enforced rules in its AGENTS.md ([project report](https://www.evanlin.com/pstack-claude-code-namecard-go/)). [templates/AGENTS.md](../templates/AGENTS.md) has both sections.

## Exceptions need a human signature

An **exception** is a human-approved, expiring waiver of one rule at one place. Rules may have exceptions, but the party being checked never signs its own. So an agent may propose an exception; only a human approves it.

Every exception has four fields, all required:

| Field | Content |
|---|---|
| rule | The rule's ID, as the check reports it. |
| reason | Why this code cannot comply. A ticket link, if any, goes here. |
| expires | The date (`YYYY-MM-DD`) after which the check fails again. |
| approved-by | The human account that approved the exception. |

Put the exception on the violating line, in the language's comment syntax. The format comes from Evan Lin's project ([project report](https://www.evanlin.com/pstack-claude-code-namecard-go/)); pstack's /correct also asks for a reason, an expiry and a human approver on the violating line.

```text
// Go example
//archtest:allow <rule> reason=<why> expires=<YYYY-MM-DD> approved-by=<human account>

# Python example
# archtest:allow <rule> reason=<why> expires=<YYYY-MM-DD> approved-by=<human account>
```

Or keep a central exception list in the check's own file. Then every loosening edits a check file, which the [write boundaries](#write-boundaries-for-agents) already protect (this skill's addition).

- **The agent never fills `approved-by`.** When it needs an exception, it stops, explains the trade-off with a concrete failure scenario, and asks. It writes the line only after a human approves.
- **Expiry warns first, then blocks only related changes** (this skill's addition). 14 days before an exception expires, a scheduled job opens a ticket. After it expires, only pull requests that touch the exempted file fail, plus the scheduled check on the [default branch](review.md#review-integrity). Unrelated pull requests and hotfixes are not blocked.
- **Confine the violation.** Move code that has to break a rule into one function, so the exception covers one place. Evan Lin's project did this for string matching it could not avoid.
- **A human reviews every exception line** (this skill's addition). A structural test can check that all four fields are present, that the date has not passed and that `approved-by` names an account on a list of human approvers. It cannot prove who approved. So a diff that adds or changes an exception line must block until the named human approves. Add a required status check that fails while the diff adds or changes an exception line, unless the code host's API shows an approving review on the current head SHA from the account named in `approved-by`, and that account is on the list of human approvers. CODEOWNERS cannot do this for inline lines, because it matches paths, not lines. A CI step that only flags the diff does not block the merge either. Or keep exceptions only in the central list, in a file owned in CODEOWNERS with code-owner review required.
- **A gate that blocks wrongly is overridden the same way.** The override is an exception with the four fields. For a [full-tier](../SKILL.md#step-0-triage-the-change) gate, the approver must be the decision-maker for that path: the human who owns it, usually its code owner. [Quarantine](verification.md#flaky-tests-and-the-3-round-breaker) of a flaky test is an exception too.

An exception is not the [escape hatch](verification.md#gates-cheap-first-staged-rollout-escape-hatch). The escape hatch never passes anything: when a gate keeps blocking, the agent stops and hands over. An exception is a human's signed, dated decision about one place in the code. Without one, a failing check stays open ([A finding is a finding](verification.md#a-finding-is-a-finding)).

## Write boundaries for agents

An agent that is judged by tests and evals can turn a run green by changing the judge instead of the work. **Write boundaries** prevent that: one table of what an agent may edit, may only add, and may not touch. This is the only such table in the skill; other files link here.

| Class | Paths | What the guard accepts |
|---|---|---|
| May edit | Build mode: the files the current task or batch is scoped to. Improve mode: `skills/`, `memory/`, `cards/` (short method notes, see [Improve mode](self-improvement.md)) and prompts that are not safety gates or verifiers. Both modes: `AGENTS.md`, only as a new version that a human reviews as a diff (Build step 5, [dreaming](self-improvement.md#agent-workflow-loop)). | Changes inside these paths. |
| Add-only | New tests, such as regression tests: new files that match the project's test-file pattern (in Go, `_test.go` files next to the code, not only files under the test directories), and new test cases added to an existing test file. | New test files, and new test cases in an existing test file when the diff changes or deletes no existing line and reuses no existing test name. Both must leave existing test results unchanged: CI runs the existing tests with and without the additions, on the same code, and requires the same result for each test. The [ratchet](#the-test-count-ratchet) must hold. Any other change to a test file, including a rename, rejects the batch. |
| Forbidden | `evals/` ([locked test sets](self-improvement.md#evals-for-improvement)); baselines, golden and snapshot files; core safety gates and verifiers; existing tests and assertions; test, eval and grader timeouts; `REVIEW.md`; CI configuration; test-runner configuration (`pytest.ini`, `addopts` in `pyproject.toml`, `conftest.py`, vitest and jest config); allowlists and central exception lists; the guard scripts and hooks themselves; check fixture directories; the feature map's acceptance criteria; each system kind's own no-go zones ([System kinds](self-improvement.md#system-kinds)). | Nothing. A new file of a forbidden kind, such as a new `conftest.py`, also rejects the batch. |

A new test file is not purely additive. In Go, it is compiled into the package's test binary, where its `init` functions, `TestMain` and package-level variable initializers run before any test. For example, an `init` function in a new `zz_regression_test.go` that replaces the package's clock can turn a failing expiry test green without touching that test. In pytest, its top-level code runs at collection, before any test, and can patch the module under test for the whole session. A scan for such code is a cheap first layer, not a substitute for the run with and without the new files.

When a forbidden file needs to change, the agent stops and asks. That change is a change to the checks: [full tier](../SKILL.md#step-0-triage-the-change), made or approved by a human, and kept out of the agent's batch.

### The guard

The **guard** is the script that enforces the table.

- **It runs where the agent cannot write**: in CI, or in a wrapper outside the repository. A pull request that edits the guard, or the CI configuration that runs it, could switch the guard off for its own run. So require code-owner review for both, which keeps such a change from merging unseen, or run the guard from a separate repository that the pull request cannot edit. This is the same idea as reading review rules from the default branch ([Review integrity](review.md#review-integrity)).
- **It sees every change since the base commit.** List every path that differs from the recorded base commit: `git diff --name-status --no-renames <base-sha>` (committed, staged and unstaged changes to tracked files) plus `git ls-files --others` (untracked files; without exclude options it also lists ignored ones). In CI, diff the pull request's head against its merge base, and fetch enough history to include it. `git status` alone misses committed changes, and a plain `git diff` misses untracked files.
- **It cannot see outside the repository.** No git comparison shows a write to another folder. Block those with a [hard boundary](#guardrails-versus-hard-boundaries), such as an OS user that can write only the agent's clone.

### Isolated clones

Run each agent batch in its own clone, with the base commit recorded, not in a linked git worktree. Linked worktrees share `.git/config` and `.git/hooks` with the main checkout. A hook or a config entry such as `core.fsmonitor` that the agent plants there survives discarding the worktree, no file listing shows it, and a later git command in the main checkout runs it. Treat the clone's own `.git` as agent-written too: run the guard in CI on the pushed commits, or copy only the working files (deletions included) into a fresh checkout of the base commit; never run git with the agent's config and hooks. A boundary violation rejects the whole batch: discard that clone. Never revert files in a shared working directory, because that also throws away a human's uncommitted work.

### The test-count ratchet

The **ratchet** is a check that the number of collected tests and the number of executed tests do not drop. Skipped tests do not count as executed. Record both numbers on the default branch and compare them in CI. This blocks the cheapest way to turn a run green: deleting or skipping a test. Coverage and mutation-score ratchets are optional additions.

### Locked acceptance criteria

The [feature map](verification.md#tests-worth-investing-in) lists user paths with entry points, selectors and expected results. If the agent can edit all of it, the agent can edit the rubric it is graded by. So split it in two. The how-to part (entry points, selectors, setup steps) stays editable. The acceptance criteria (the expected results) are locked:

- Keep them in `evals/`, or on the forbidden list with a CODEOWNERS entry.
- Change them only with human approval, and never in the same pull request as feature code.
- For high-risk flows, you may keep some acceptance cases in CI only, where the agent cannot read them.

Read-only tests are a first layer, not the whole defence. The [ImpossibleBench study](https://arxiv.org/html/2510.20270v1) found that read-only tests stop test edits without hurting task success, but do not stop code that special-cases the tested inputs or overrides comparison operators. Hidden tests nearly ended cheating but lowered task success, which is why this file keeps them for high-risk flows.

### Where this comes from

Andrew Martin runs a nightly job in which an agent rewrites his instruction files. Writable paths come from a shell allowlist, and out-of-bounds edits are reverted and reported. His post states the principle: "Enforce it in code, don't request it in prose." ([post](https://www.andrewmart.in/blog/agent-that-rewrites-my-instructions)). His setup commits changes directly; requiring a pull request that a human reviews is this skill's stricter variant. Karpathy's [autoresearch](https://github.com/karpathy/autoresearch), a personal experiment, shows the minimal form: the agent edits one training file, and the evaluation file is read-only.

## Context hygiene

Public studies report that models often do worse when long or irrelevant context is added. Irrelevant sentences lowered accuracy on math word problems (Shi et al., ICML 2023, [paper](https://proceedings.mlr.press/v202/shi23a.html)). Facts placed in the middle of a long input were used less well (Liu et al., TACL 2024, [paper](https://aclanthology.org/2024.tacl-1.9/)). Every model in Chroma's 2025 study became less reliable as its input grew ([context rot study](https://www.trychroma.com/research/context-rot)). Treat always-loaded context as a budget: every line in it is paid for in every session, whether or not the task needs it.

### AGENTS.md size budget

Keep the root instruction file (AGENTS.md or CLAUDE.md, the file loaded into every session) at **8,000 characters or fewer**. Count characters, not bytes, for example with Python `len(text)`. As guidance only, that is about 100–200 lines. Both are the author's working values, not an outside standard. This is the only place the budget is defined; every other file links here.

Why these values:

- OpenAI's root AGENTS.md is about 100 lines and works mainly as a table of contents pointing into `docs/` ([harness engineering post](https://openai.com/index/harness-engineering/)).
- Basis's root AGENTS.md is about 300 lines, with module rules in more than 100 nested AGENTS.md files ([Basis, How we made our monorepo ergonomic for agents](https://www.getbasis.ai/blogs/how-we-made-our-monorepo-ergonomic-for-agents)). That is its current size, not a cap.
- Claude Code's docs advise keeping CLAUDE.md under 200 lines ([Claude Code memory docs](https://code.claude.com/docs/en/memory)).
- Cloudflare's AI code review flags AGENTS.md files over 200 lines as context bloat ([Cloudflare's AI code review post](https://blog.cloudflare.com/ai-code-review)).
- Trail of Bits, in a similar practice, keeps its always-loaded global CLAUDE.md at about 100 lines and puts details in path-scoped rules ([trailofbits/claude-code-config](https://github.com/trailofbits/claude-code-config)).

The limits built into the tools are caps, not targets. Codex stops merging AGENTS.md files at 32 KiB by default ([Codex AGENTS.md docs](https://learn.chatgpt.com/docs/agent-configuration/agents-md)). Claude Code warns when a single CLAUDE.md, rules file or imported file reaches 40,000 characters, for a 200K-token context window ([Claude Code memory docs](https://code.claude.com/docs/en/memory)).

Why characters: most CJK characters take 3 bytes in UTF-8, so a byte count such as `wc -c` would cut a Chinese file's budget to about a third. To measure: `python -c "print(len(open('AGENTS.md', encoding='utf-8').read()))"`.

When the root file passes the budget, trim it: move module rules into nested AGENTS.md files, and situational know-how into skills or cards that load on demand. [Dreaming](self-improvement.md#agent-workflow-loop) is the scheduled form of this trim.

### The root file is a map

The root file holds only what every task needs: global principles, a directory guide, verification commands and links into `docs/`. Contract details live in `docs/`. Module rules live in nested AGENTS.md files next to the code they govern. The root file is a map, not a diary: history and lessons belong in not-canon files (below).

AGENTS.md is an open format, and with nested files the nearest one wins ([agents.md](https://agents.md/)). Claude Code reads AGENTS.md directly only from version 2.1.277, and only when there is no CLAUDE.md; otherwise, or on older versions, import it from CLAUDE.md with `@AGENTS.md` ([Claude Code memory docs](https://code.claude.com/docs/en/memory)).

### Default-no

**Default-no**: always-loaded context stays out unless it reliably changes agent behaviour. This is Basis's principle: tokens that do not change behaviour are a tax on every session, so exclusion is the default and each line has to earn its place. Its test for an AGENTS.md line is whether most tasks in that directory need it; if not, move the line ([Basis's post](https://www.getbasis.ai/blogs/how-we-made-our-monorepo-ergonomic-for-agents)). Applying the same test to the names and descriptions of installed skills, and to MCP servers whose tool definitions load up front, is this skill's extension.

### Canon and not-canon

**Canon** is the current single source of truth: instruction files, skills, `docs/` and contracts. **Not-canon** is plans, notes, review drafts and [signals](self-improvement.md#agent-workflow-loop): dated records of intent and history, which are not auto-loaded. Agents may read not-canon. The risk is an agent taking an old plan for the current state.

This follows Basis's Canonicality principle: every artifact is either the source of truth for the current state or a record of intent and history, never both ([Basis's post](https://www.getbasis.ai/blogs/how-we-made-our-monorepo-ergonomic-for-agents)). Tests enforce canon but are not canon. Keeping contracts in `docs/` as canon, classing review drafts, exploration notes and signals as not-canon, and dating or archiving not-canon files are this skill's additions.

### Doc gardening

**Doc gardening** keeps canon in step with the code. The term is OpenAI's: a recurring agent opens fix-up pull requests for docs that no longer match the code ([harness engineering post](https://openai.com/index/harness-engineering/)). Basis runs a daily scanner for stale, contradictory, duplicate, broken or missing context, and a daily worker that makes small fixes ([Basis's post](https://www.getbasis.ai/blogs/how-we-made-our-monorepo-ergonomic-for-agents)). Prefer a scheduled job like these over tidying by hand.

### Mount only the skills a project needs

Each installed skill costs context even when it is not used: its name and description load into every session ([Agent Skills specification](https://agentskills.io/specification)). The [microsoft/skills README](https://raw.githubusercontent.com/microsoft/skills/main/README.md) advises copying only the skills the current project needs, because extra skills dilute attention and waste tokens. The [getsentry/skills README](https://raw.githubusercontent.com/getsentry/skills/main/README.md) keeps a skill that only makes sense in one repository inside that repository. The author mounts 1–3 domain skills per project (author's working value).

- **Placement.** Keep project-only skills in the repository. [Codex](https://learn.chatgpt.com/docs/build-skills), [Pi](https://unpkg.com/@earendil-works/pi-coding-agent@1.5.2/docs/skills.md) and [Antigravity](https://antigravity.google/docs/skills) read `.agents/skills/`. Claude Code reads `.claude/skills/`, and its docs do not mention `.agents/skills/`, so for Claude Code use `.claude/skills/` or a symlink ([Claude Code skills docs](https://code.claude.com/docs/en/skills)).
- **Vendoring.** Commit a copy of each outside skill with its source and licence recorded, and pin its version, so an upstream change cannot alter your workflow without a diff. Sentry's dotagents (beta) is one example: a manifest declares the skills, a lockfile pins each commit and SHA-256, and installed skills are committed to git ([dotagents docs](https://docs.sentry.io/ai/dotagents)).

## Guardrails versus hard boundaries

A **guardrail** is a prompt, an instruction file or a hook. It stops common mistakes, not a determined bypass. A **hard boundary** is a limit enforced by permissions the agent does not hold. Before you rely on a protection, know which kind it is.

The README of Trail of Bits' [claude-code-config](https://github.com/trailofbits/claude-code-config) says hooks are not a security boundary, because prompt injection can work around them. (Prompt injection is text in a file, web page or tool result that tries to give the agent new instructions.) In that setup, hooks block known-bad patterns such as `rm -rf` or a push to main. When permission prompts are bypassed, the OS sandbox is what prevents damage; without the sandbox, deny rules do not stop Bash commands.

| Layer | Examples | Stops | Does not stop |
|---|---|---|---|
| Prompts and AGENTS.md | "Never charge a user twice." | Honest mistakes and style drift. | A rule forgotten in a long context, a reasoning error, prompt injection. |
| Hooks | Block `rm -rf` before it runs; run lint before a commit. | Common dangerous commands, a forgotten lint run. | Prompt injection, or the same action written in a form the pattern misses. |
| In-process path guards | Go `os.Root`; Linux `openat2` with `RESOLVE_BENEATH`. | `..` and symlink escapes in one process's file access. | Mounts inside the root (including bind mounts), `/proc` files and device files (see the [Go docs](https://pkg.go.dev/os#Root)); hard links that already point outside the root; code that opens files some other way. |
| Hard boundaries | An OS-level sandbox, a separate OS user or a VM; gVisor-class isolation; least-privilege database and API credentials; an egress allowlist; an approval in a web UI that the agent cannot drive, or that needs a fresh human factor such as a passkey prompt. | Overspend, cross-tenant access and writes outside the allowed root, provided the boundary has no defect and the agent holds no credential that bypasses it. | Defects or misconfiguration in the boundary itself: a container escape, over-broad credentials, a sandbox switched off. |

- An **in-process path guard** is a directory-handle API such as Go `os.Root`, or Linux `openat2` with `RESOLVE_BENEATH`. It reduces path escapes inside one process; it is not an OS sandbox. Implementations have bugs too: in 2026, Go fixed a Unix symlink escape ([GO-2026-4970](https://pkg.go.dev/vuln/GO-2026-4970)) and a Windows junction escape ([GO-2026-6604](https://pkg.go.dev/vuln/GO-2026-6604)) in `os.Root`, so keep the toolchain patched. The checklist item is in [invariant 2](invariants.md#2-trust-boundaries-and-isolation).
- Of the hard boundaries in the table, only the OS sandbox comes from Trail of Bits; the rest of the list is this skill's. Database constraints and server-side gates count as hard boundaries only when the agent's credentials cannot change or skip them, for example a database role with no right to alter the schema (this skill's extension).
- Never make a guardrail the only protection for money, permissions or another tenant's data.

## Third-party skill supply chain

A skill, plugin or MCP server you install acts with your agent's permissions, and its text enters your agent's context. Skill text alone can carry prompt injection: Snyk found 76 confirmed malicious payloads in Markdown instructions among 3,984 skills ([Snyk's ToxicSkills post](https://snyk.io/blog/toxicskills-malicious-ai-agent-skills-clawhub/)). So check a skill before you install it, and install from a tag or commit that you have read.

The checks are **fail-closed**: a check that fails, errors or cannot run means reject. PayPal's skills registry runs four fail-closed checks: structure, sensitive data, harmful content and LLM safety ([PayPal's enterprise skills post](https://developer.paypal.com/community/blog/agent_skills_at_enterprise_scale)). This skill keeps them and adds three of its own:

| Check | Reject when | From |
|---|---|---|
| Structure | SKILL.md, its frontmatter or its naming is invalid. | PayPal |
| Sensitive data | The files contain personal data, tokens or credential-like values. | PayPal |
| Harmful content | Instructions or scripts contain destructive commands. | PayPal |
| LLM safety | The text contains prompt injection, hidden instructions, data exfiltration or requests for over-broad access. | PayPal |
| Scripts and hooks | Nobody has read every script and hook, or one makes hidden network calls, reads environment variables or credentials, or writes outside its folder. | This skill |
| Licence | The licence is missing or does not fit your use, for example share-alike terms in a closed-source product. | This skill |
| Project trust | A cloned repository's `.mcp.json`, hooks or scripts would be trusted automatically. Review them before you enable them. | This skill |

Snyk's [agent-scan](https://github.com/snyk/agent-scan) can help with the sensitive-data, harmful-content and LLM-safety checks. Know its terms: it sends skill content to Snyk's API after redacting secrets, and it needs a Snyk API token. Treat its result as a signal; a person still reads the files.

These checks apply to this skill too.

## Governance depth by team size

Process has a cost, and a heavy process that people route around protects less than a light one they follow. Start small, and add a layer when a real failure shows the need.

| Team | Set up | Skip for now |
|---|---|---|
| Solo developers and small teams | A short AGENTS.md within the [size budget](#agentsmd-size-budget); contract docs in `docs/`; 2–5 structural tests for the most damaging bug classes (author's starting point), run by the local check script and required in CI; a few global skills; a SPEC.md next to each important skill you write (the [getsentry/skills README](https://raw.githubusercontent.com/getsentry/skills/main/README.md) recommends one for new or heavily changed skills). | A company-wide skills registry tied to identity and access management, an internal skills marketplace portal, daily auto-PR bots. |
| Larger teams, where several teams share skills and agents | AutoScout24's two-tier model: a separate skills repository with CODEOWNERS, a required CI linter and semantic versioning; teams update their own plugins, and platform engineering gates new ones ([AutoScout24's skills marketplace post](https://tech.autoscout24.com/blog/posts/designing-a-coding-agent-skills-marketplace/)). Cloudflare's risk-tiered AI review of every merge request, where a coordinator sorts each one as trivial, lite or full and sends it to specialist review agents ([Cloudflare's AI code review post](https://blog.cloudflare.com/ai-code-review)). PayPal's release review: passing every automated check still needs an admin's approval, and evals are optional, planned as non-blocking signals at first ([PayPal's enterprise skills post](https://developer.paypal.com/community/blog/agent_skills_at_enterprise_scale)). | Heavy approval processes before people have tried the tools. |
