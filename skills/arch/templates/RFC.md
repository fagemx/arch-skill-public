<!--
RFC / Design Doc skeleton from the arch skill. Copy it to docs/rfcs/<NNN>-<name>.md and replace every <placeholder>.
Fill it at the depth the risk tier asks for (see "Design depth"). Trivial changes need no RFC.
Tiers: the arch skill, SKILL.md, section "Step 0: Triage the change". Depth per blueprint: references/blueprints.md, section "When to draw which blueprint".
Section guidance: the arch skill, references/blueprints.md, references/invariants.md and references/review.md.
Delete the guidance comments when you fill in the file.
-->

# RFC: `<name>`

- **Decision-maker**: `<person who decides>`
- **Status**: Draft / In red-team review / Approved / Implemented
- **Risk tier**: `<lite | full>`, from the path and pattern table in `REVIEW.md`
- **System kind**: `<game | content pipeline | enterprise service | agent workflow | default baseline>`
- **Target scale**: `<for example: one user on one machine / a small team / many tenants>`

## Design depth

- **lite**: fill Context and goals, Non-goals, the affected rows of Invariants, and the blueprint that matches the change, if any.
- **full**: fill every section.

## Context and goals

- **Problem**: `<who has which problem, and what happens today>`
- **Goals**: `<what this change achieves>`
- **Acceptance criteria** (measurable):
  1. `<for example: two concurrent requests with the same idempotency key produce one charge>`
  2. `<criterion>`

## Non-goals

<!-- What this phase explicitly excludes. The most important guard against over-design. -->

1. `<for example: no multi-region failover in this phase>`
2. `<non-goal>`

## Blueprints

<!-- Draw only what the tier asks for. Review questions for each blueprint: the arch skill, references/blueprints.md. -->

### Blueprint 1: Component and trust-boundary topology

```mermaid
flowchart LR
  %% Components, networks, and which links carry untrusted input or privileged traffic
```

### Blueprint 2: Core state machine

```mermaid
stateDiagram-v2
  %% States, transitions, and who recovers each in-progress state
```

### Blueprint 3: Critical sequence

```mermaid
sequenceDiagram
  %% The step order where money moves, permissions change or data becomes visible
```

### Blueprint 4: Failure mode matrix

<!-- One row per serious failure. Every row names the automated test that covers it. -->

| What breaks | When | Expected behaviour | Protection | Test |
|---|---|---|---|---|
| `<failure or attack>` | `<trigger>` | `<what the system does>` | `<constraint, lock, check or limit>` | `<test name or path>` |

## Invariants

<!-- One row per invariant. Write "N/A, because ..." when an invariant does not apply. Checklist: the arch skill, references/invariants.md. -->

| Invariant | Guarantee | Weakest point or residual risk | Automated check |
|---|---|---|---|
| 1. Money and state conservation | `<mechanism>` | `<residual risk>` | `<check>` |
| 2. Trust boundaries and isolation | `<mechanism>` | `<residual risk>` | `<check>` |
| 3. Concurrency, lock order and idempotency | `<mechanism>` | `<residual risk>` | `<check>` |
| 4. Bounded resources | `<mechanism>` | `<residual risk>` | `<check>` |
| 5. Contracts and module boundaries | `<mechanism>` | `<residual risk>` | `<check>` |
| 6. Observability and recovery | `<mechanism>` | `<residual risk>` | `<check>` |

## Alternatives considered

<!-- At least two options for each real decision, in plain language; recommend one, and the decision-maker decides (the arch skill, references/blueprints.md, section "Trade-off table"). Example decision for file uploads. A: a staged upload to object storage with a presigned URL, validated on the server before the file is marked ready. B: stream small files through the API with a byte counter, validate them, and write them straight to their final location. -->

| | Option A (recommended) | Option B |
|---|---|---|
| In one sentence | `<description>` | `<description>` |
| Benefits | `<benefits>` | `<benefits>` |
| How it fails | `<failure scenario>` | `<failure scenario>` |
| Cost now | `<cost>` | `<cost>` |
| Cost of changing later | `<cost and why>` | `<cost and why>` |

- **Decision**: `<option>`, chosen by `<decision-maker>` on `<YYYY-MM-DD>`, because `<reason>`.

## Contracts

- **API endpoints and error codes**: `<endpoints, requests, responses and error codes, or the path of the contract file>`
- **Schema and global lock order**: `<tables and constraints; lock order, for example orders → payments → ledger>`
- **Worker or event payloads**: `<fields, idempotency key, retry and timeout rules>`

## Verification plan

<!-- Every invariant row and every failure-matrix row gets a check, shown to fail on a known-bad version. See the arch skill, references/verification.md, section "Prove every check can fail". -->

| Covers | Check | Layer | Must-fail proof |
|---|---|---|---|
| `<invariant or failure row>` | `<test or rule name>` | `<static / unit or property / integration or concurrency / E2E / differential / model checking / review>` | `<historical bug or deliberately broken variant it fails on>` |

## Rollout in batches

<!-- Greenfield order: contracts → core → workers → frontend. On a live system, change schemas with expand/contract; see the arch skill, references/review.md, section "Template C: batched fixes". -->

| Batch | Scope | Gates (commands) | Done when |
|---|---|---|---|
| 1 | Contracts | `<commands>` | `<criterion>` |
| 2 | Core | `<commands>` | `<criterion>` |
| 3 | Workers | `<commands>` | `<criterion>` |
| 4 | Frontend | `<commands>` | `<criterion>` |

## Red-team review record

<!-- Template A, run by an independent agent before any code exists. See the arch skill, references/review.md, section "Template A: design red-team review". -->

- **Reviewer**: `<independent agent or person>`
- **Date and design version**: `<YYYY-MM-DD>`, `<commit SHA of this file>`
- **Open P0/P1 items**: `<IDs, or none>`
- **Verdict**: `<ready to build / fix these P0/P1 design points first>`

| ID | Severity | Finding | Status |
|---|---|---|---|
| `<RT-1>` | `<P0–P4>` | `<summary>` | `<fixed / deferred by the decision-maker / open>` |

## Open questions and decisions

| Question | Options | Decision | Chosen by | Date |
|---|---|---|---|---|
| `<question>` | `<A / B>` | `<decision, or open>` | `<decision-maker>` | `<YYYY-MM-DD>` |
