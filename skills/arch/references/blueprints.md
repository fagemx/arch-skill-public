# The four blueprints

Sources: [docs/en/sources.md](../../../docs/en/sources.md). Rules without a link are the author's practice.

The four blueprints and the trade-off table let the decision-maker (the human who owns a decision) check and challenge the main architecture decisions without reading every line of code, starting before any code is written. They do not replace code review; they give it a baseline to check against. Concurrency and transaction bugs hide in the code, so the details still need review reports and test evidence.

Contents:

- [When to draw which blueprint](#when-to-draw-which-blueprint)
- [Blueprint 1: Component and trust-boundary topology](#blueprint-1-component-and-trust-boundary-topology)
- [Blueprint 2: Core state machine](#blueprint-2-core-state-machine)
- [Blueprint 3: Critical sequence](#blueprint-3-critical-sequence)
- [Blueprint 4: Failure mode matrix](#blueprint-4-failure-mode-matrix)
- [Trade-off table](#trade-off-table)

| # | Blueprint | What it shows | What it catches |
|---|---|---|---|
| 1 | Component and trust-boundary topology | Components, networks, and which links carry untrusted input or privileged traffic. | Addresses a client cannot reach, untrusted input on a privileged path, components with no job to do. |
| 2 | Core state machine | States, transitions, and who recovers each in-progress state. | Stuck records, overwrites, transitions that collide. |
| 3 | Critical sequence | The step order where money moves, permissions change or data becomes visible. | Two writes that can drift apart, and data that takes effect before it is validated. |
| 4 | Failure mode matrix | The worst failures, expected behaviour, the protection, and the automated test for each row. | Failures nobody planned for, and protections nobody tested. |

These diagrams use an example web service with billing and background jobs; replace them with your system. Draw in Mermaid or another text format, so a blueprint changes in the same diff as the design. Under blueprints 1 to 3, answer the three questions in writing; the decision-maker checks the answers against the diagram.

## When to draw which blueprint

Each blueprint answers a different question, so match it to what the change touches.

| The change adds or alters | Draw |
|---|---|
| A component, a service or a network path | Blueprint 1 |
| A status field or a state transition | Blueprint 2 |
| A multi-step flow where money moves, permissions change or data becomes visible | Blueprint 3 |
| A failure that would hurt users or data | One row of blueprint 4 |

The risk tier from [step 0](../SKILL.md#step-0-triage-the-change) sets how many to draw:

- **trivial**: none.
- **lite**: only the blueprint that matches the change, or none if nothing matches.
- **full**: for a design change, all four, plus a [trade-off table](#trade-off-table) for each real decision, written into an RFC / Design Doc based on [templates/RFC.md](../templates/RFC.md). A [red-team review](review.md#template-a-design-red-team-review) then attacks the design before the code is written. A full-tier fix that keeps the design first updates the blueprint it affects, at least its failure-mode row.

## Blueprint 1: Component and trust-boundary topology

Draw every component, the network it runs in, and every link between components. Label each link with what crosses it.

```mermaid
flowchart LR
    Browser["Browser (public internet)"] -->|"HTTPS, session cookie + CSRF token"| Proxy["Reverse proxy"]
    Agent["CLI or local agent (bearer token)"] -->|"HTTPS"| Proxy
    Proxy --> API["API server"]
    API -->|"private network: transactions"| PG[("PostgreSQL")]
    API -->|"private network: cache, revocation tombstones, pub/sub"| Redis[("Redis")]
    API -->|"private network: bucket operations"| Store[("Object storage")]
    Browser -.->|"presigned URL for the public endpoint"| Store
    Worker["Async worker (private network)"] -->|"worker credential + lease token"| API
    Worker -.->|"presigned URL for the internal endpoint"| Store
```

Object storage has two endpoints. The signature of a presigned URL covers the host name (as in SigV4), so a URL signed for the internal host fails in the browser, and rewriting the host afterwards breaks the signature. The API signs browser URLs for the public endpoint and worker URLs for the internal one ([invariant 5](invariants.md#5-contracts-and-module-boundaries)).

Questions for the decision-maker:

1. Can each client outside the private network, such as the browser or the CLI, resolve and reach every address it is given? An internal host name handed to a browser fails there and exposes the internal network layout.
2. Which links carry untrusted input, and which are privileged internal channels?
3. For each box, what breaks if you remove it? A box whose removal breaks nothing yet is a candidate to cut.

## Blueprint 2: Core state machine

Draw the states of the main record, every transition, and the check each transition makes. The example is a paid background job.

```mermaid
stateDiagram-v2
    [*] --> QUEUED: create (same transaction as the charge hold)
    QUEUED --> RUNNING: worker claims (issues a lease token)
    RUNNING --> RUNNING: heartbeat (lease token matches, lease not expired)
    RUNNING --> SUCCEEDED: complete (lease token and output key match)
    RUNNING --> QUEUED: fail or reaper timeout (retries left, same idempotency key, with backoff)
    RUNNING --> FAILED: retries used up, failure known (refund)
    RUNNING --> RECONCILING: reaper timeout, provider has no idempotency key or status lookup
    RECONCILING --> SUCCEEDED: provider records show the call ran
    RECONCILING --> QUEUED: it did not run (retries left)
    RECONCILING --> FAILED: it did not run, retries used up (refund)
    SUCCEEDED --> [*]
    FAILED --> [*]
```

- Here the queue is a table in the same database, so the job is created in the same transaction as the charge hold, and a crash cannot leave a charge with no job. Complete settles the hold and the move to FAILED refunds it once the outcome is known, each together with the state change ([invariant 1](invariants.md#1-money-and-state-conservation)).
- Each claim issues a lease token, and every later write (heartbeat, complete, fail) must present it. A worker whose lease expired is fenced off: its writes are rejected, and it can only upload to the output key of its own attempt ([invariant 3](invariants.md#3-concurrency-lock-order-and-idempotency)).
- The reaper is a background job that returns expired claims to QUEUED. It is the answer to "who recovers RUNNING?".
- A reaper timeout leaves a paid call's outcome unknown. Retry with the same idempotency key; if the provider has neither keys nor a status lookup, RECONCILING holds the job until the provider's records settle the outcome, with no resend and no refund before that ([invariant 3](invariants.md#3-concurrency-lock-order-and-idempotency)).

Questions for the decision-maker:

1. For each in-progress state: if the process dies while a record is in it, what brings the record back? Every in-progress state needs a named recovery path. If the process was waiting on a paid call, what settles that call's outcome before a retry or a refund?
2. If the user cancels, edits the data or submits again halfway through, can two transitions collide?
3. After a terminal state (SUCCEEDED or FAILED), can a late report from a stale worker change it back?

## Blueprint 3: Critical sequence

Draw the step order where money moves, permissions change or data becomes visible. The example is a staged upload: the file lands in a temporary staging area, the server validates it, and only then copies it to the canonical key, the permanent location the app serves from.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API server
    participant DB as PostgreSQL
    participant S as Object storage

    C->>A: 1. InitUpload (declared size and SHA-256)
    A->>DB: record PENDING with a staging key
    A-->>C: presigned POST for the staging key, with a size limit
    C->>S: 2. upload the file to the staging key
    C->>A: CommitUpload (upload_id)
    A->>S: 3. stream the object, check SHA-256, size, magic bytes, image dimensions
    A->>S: 4. copy to the canonical key, bound to the validated version
    A->>DB: 5. mark READY, pointing to the canonical key
    A-->>C: READY asset
    Note over C,A: 6. a repeated CommitUpload for the same upload_id returns READY
```

1. InitUpload declares the size and SHA-256. The API records PENDING with a staging key and returns a presigned POST (a short-lived signed upload form) limited to that size.
2. The client uploads to the staging key, then calls CommitUpload with its `upload_id`.
3. The API streams the object and checks the full SHA-256, the size, the magic bytes (the first bytes of a file, which reveal its real format) and, for images, the dimensions before decoding.
4. The API copies the object to the canonical key, bound to the bytes it validated: on a versioned staging bucket, it copies the VersionId it validated. Without this binding, the client can re-upload to staging between check and copy, and unvalidated bytes become the asset. An `x-amz-copy-source-if-match` check on the ETag is not enough: the ETag is often an MD5 of the data, and the uploader can make two different files with the same MD5. If the staging bucket is not versioned, copy first to a key only the server can write, then validate that copy.
5. The API marks the asset READY and returns it. Staging objects expire through the bucket's lifecycle rule. The API never deletes them before READY: a crash between that delete and READY would leave the asset PENDING with its source gone.
6. CommitUpload is idempotent (safe to repeat): for the same `upload_id`, if the canonical object exists and its hash matches, it returns READY. If a crash hits between steps 4 and 5, the client's retry finishes the job.

Serve uploads with a fixed `Content-Type` and `X-Content-Type-Options: nosniff`, and re-encode images. Serve inline only inert types that the server chose, such as raster images it re-encoded. Serve everything else, including SVG and HTML, with `Content-Disposition: attachment`, or from a separate cookieless domain with `Content-Security-Policy: sandbox`: with its correct type, an SVG or HTML file still runs its script when opened directly. Magic bytes do not stop a polyglot (a file that is valid as two formats at once) or a decompression bomb (a small file that decodes to a huge image). The checklist item is in [invariant 3](invariants.md#3-concurrency-lock-order-and-idempotency).

Alternative B for the RFC's trade-off table: stream small files through the API with a byte counter, validate them, and write straight to the canonical key. There is no staging step, so there is no window between check and copy; the cost is API bandwidth and connection time for every upload.

Questions for the decision-maker:

1. At which arrow is money actually taken, or does data become visible to others? Is a crash before that point safe?
2. Can the client skip or replay a step, for example swap the file after it gets the upload URL?
3. Does any step make the user wait a long time, for example a synchronous call to a third-party API? If so, should it become an async job?

## Blueprint 4: Failure mode matrix

Write down the worst failures: what breaks, when, what the system should do, what protects it, and which automated test proves it.

| What breaks | When | Expected behaviour | Protection | Test |
|---|---|---|---|---|
| A user presses the same button 5 times in one second. | Charging or deducting quota, creating a job | One charge and one job; the other requests replay the first result. | `Idempotency-Key` plus a unique constraint | Concurrent integration test against the production database engine (barriers or two connections) |
| Worker A times out, worker B finishes the job, then A comes back, uploads and reports complete. | Async job | A's upload cannot reach B's output key; A's complete returns 409 Conflict. | Per-attempt output key; lease token checked on every write | Concurrent integration test against the production database engine (barriers or two connections) |
| A token is revoked while a request that read the old state from the database is about to refill the cache. | Logout, token revocation | The cache does not bring the token back. Long-lived connections close within the [re-validation interval](invariants.md#2-trust-boundaries-and-isolation). | A revocation marker (tombstone) in the cache, and a refill that writes only if no tombstone exists, in one atomic step; periodic re-validation and a maximum lifetime for long-lived connections; pub/sub only speeds up the close | Concurrent integration test against the production database and cache engines (a barrier between the stale read and the cache write) |
| A disguised upload: it declares a valid hash and type, but the bytes are oversized or malicious. | File upload | The staging policy rejects oversized files; commit rejects a hash, size, format or dimension mismatch and never marks READY; the copy is bound to the validated bytes. | Staging-to-canonical copy bound to the validated bytes; streaming hash check | Integration tests against an S3-compatible store: oversized file, wrong hash, wrong magic bytes, re-upload between check and copy |
| The page reloads, or a background event arrives, while the user is editing. | Editing in the browser | After a reload, sign-in and CSRF state recover. Background updates touch only fields the user has not changed, so unsaved drafts survive. | Same-origin CSRF token recovery; tracking of edited (dirty) fields | Frontend component test |

Every row must map to an automated test. Until its test exists and has failed on a [deliberately broken variant](verification.md#prove-every-check-can-fail), for example the same code without the unique constraint, mark the row unverified.

- Run concurrency tests against the production database engine, not an in-memory fake: locks, isolation and constraints behave differently in a fake. Force the bad interleaving with a barrier (a test hook that holds one transaction at a chosen point) or with two connections, then assert the unique constraint or the conditional update. The full-tier concurrency gate in [review.md](review.md#review-actions-by-tier) runs tests like these.
- A data-race detector, such as Go's `-race` or ThreadSanitizer, is a supplement only. It sees in-memory races on the paths a test runs, not lost updates, duplicate submissions or lock-order deadlocks in the database.

## Trade-off table

Use this format whenever you put a real decision to the human, in an RFC or in a chat reply. A real decision is one where reasonable options fail in different ways or cost different amounts to reverse. A choice with one sensible answer is not a real decision: state the answer and the reason, without a table.

- Give at least two options. Never ask the decision-maker to approve a single option.
- Write for a non-specialist: explain each term before you use it, and describe failures as concrete events. For a P0 or P1 risk, use the failure timeline format from [review.md](review.md#severity-and-origin).
- Mark one option as recommended and give the reason in one line. Describe its failure as concretely as the others; a weak straw-man alternative turns the table into a single option in disguise.
- The decision-maker decides. Record the choice, who made it and the date in the RFC, when there is one.

| | Option A (recommended) | Option B |
|---|---|---|
| In one sentence | What the option does, in plain words. | ... |
| Benefits | What it gives the users or the team. | ... |
| How it fails | A concrete failure scenario: what happens, to whom, and when. | ... |
| Cost now | The work to build it and the cost to run it. | ... |
| Cost of changing later | Low / medium / high, with the reason (for example a data migration, a public API change, or money that cannot be recovered). | ... |

### Example: fail-closed or fail-open

A new paid feature calls an outside API that charges per request. The billing ledger for the feature is not configured yet. What should the code do when the ledger setting is missing? Fail-closed means refusing the request; fail-open means letting it through ([invariant 1](invariants.md#1-money-and-state-conservation)).

| | A: fail-closed (recommended) | B: fail-open |
|---|---|---|
| In one sentence | Without a configured ledger, refuse the paid request with a clear error. | Without a configured ledger, run the request and bill later, if at all. |
| Benefits | No unbilled work; a configuration mistake shows up at once. | The feature works before billing is ready. |
| How it fails | A deploy ships without the ledger setting. Every paid request returns an error until someone fixes it. Users are blocked, but no money is lost. | A deploy ships without the ledger setting. Every user runs paid jobs for free. The provider's invoice arrives at the end of the month, and no ledger record exists to charge anyone. |
| Cost now | One configuration check, an error path and a test for it. | None. |
| Cost of changing later | Low: relaxing the check later is a small code change. | High: adding the check later is easy, but usage that was never recorded cannot be billed afterwards. |

Recommendation: A. Its failure is loud and costs no money; B's failure is silent and costs money every day it lasts. Invariant 1 already makes fail-closed the default on money paths; the table shows the decision-maker what that default costs.
