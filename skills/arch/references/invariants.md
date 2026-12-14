# The six invariants

Sources: [docs/en/sources.md](../../../docs/en/sources.md). Rules without a link are the author's practice.

These six are the high-severity risk types the author meets most often in design and code reviews; the list is broad but not a complete incident taxonomy. Use it at step 2 of [Build mode](../SKILL.md#build-mode) to check a design, to fill the Invariants section of an [RFC](../templates/RFC.md), and as the areas a [review](review.md) inspects. Passing it does not prove a system safe; it makes common high-severity gaps visible early.

Two public sources point to causes that need their own items. Google's SRE book reports that about 70% of outages come from changes to a live system ([introduction](https://sre.google/sre-book/introduction/)). Yuan et al. found that 92% of the catastrophic failures in the distributed systems they studied came from mishandled non-fatal errors that the software had explicitly reported ([OSDI '14](https://www.eecg.utoronto.ca/~stumm/Papers/Yuan-OSDI-14.pdf)). So invariant 6 also covers staged, reversible change and tests of error-handling paths.

Contents:

- [How to use this checklist](#how-to-use-this-checklist)
- [1. Money and state conservation](#1-money-and-state-conservation)
- [2. Trust boundaries and isolation](#2-trust-boundaries-and-isolation)
- [3. Concurrency, lock order and idempotency](#3-concurrency-lock-order-and-idempotency)
- [4. Bounded resources](#4-bounded-resources)
- [5. Contracts and module boundaries](#5-contracts-and-module-boundaries)
- [6. Observability and recovery](#6-observability-and-recovery)
- [Concept map for Learn mode](#concept-map-for-learn-mode)

## How to use this checklist

- Each item has a short name and a trigger in plain words ("If background workers claim jobs: …"). An item applies when its trigger matches the system.
- Mark an item that does not apply "N/A, because …" with a one-line reason. A reason can be checked and disputed; a bare "N/A" cannot.
- Trim by the change's tier ([step 0](../SKILL.md#step-0-triage-the-change)). At trivial, skip the checklist. At lite, check only the invariants the change touches. At full, answer every item or mark it N/A with its reason.
- Trim by the target scale (stated in the RFC when there is one) and by team size ([governance depth](harness.md#governance-depth-by-team-size)). A single-user tool on one machine needs no tombstones, fencing tokens or staged uploads; mark them N/A for that reason, and revisit them when the scale grows.
- An invariant names an area to inspect, not a severity. Review sets severity by impact and exploitability ([severity and origin](review.md#severity-and-origin)).
- Rules are language-neutral. Snippets are labelled with their language ("Go example") and show one way to meet a rule, not the only way.
- Each section opens with its plain meaning. Use it to explain the risk to someone who does not know the mechanism.

## 1. Money and state conservation

**Plain meaning:** a charge and the work it pays for succeed or fail together; value is never created or lost.

- [ ] **Ledger consistency.** If the system keeps a ledger of money or quota: decide whether the core ledger is strongly consistent (each movement is one transaction on one ledger) or reconcilable (idempotent movements plus a reconciliation job that finds and repairs differences). Write down which one and what it costs, so the decision-maker (the human who owns the decision) can choose. The choice decides how errors surface: as a failed transaction, or as a difference that reconciliation must catch.
- [ ] **Two-phase hold.** If a paid operation runs asynchronously or for a long time: reserve the amount first, settle it only when the work succeeds, and refund it on failure or expiry. A synchronous operation that completes inside one transaction needs no hold.
  - Make settle and refund conditional transitions (`UPDATE holds SET status = 'SETTLED' WHERE id = ? AND status = 'RESERVED'`) and check the number of rows updated, so only one of them can win a race.
  - When the outcome of an external call is unknown, reconcile with the provider before refunding. A refund issued while the work may still have succeeded gives that work away.
- [ ] **Charge and job together.** If a charge or quota deduction starts background work: write the hold and the job in one transaction when the queue is a table in the same database (for example a queue that workers read with `FOR UPDATE SKIP LOCKED`).
  - With a separate broker (Kafka, SQS, Redis), write an outbox row in the same transaction as the hold, relay it to the broker at least once, and have consumers deduplicate by task ID (microservices.io, [Transactional outbox](https://microservices.io/patterns/data/transactional-outbox.html)).
  - Without this, a crash between two separate writes either charges for work that never starts or starts work that nobody paid for.
- [ ] **Fail-closed.** If a path charges money or grants access: when its ledger is not set up, its configuration is missing or a check fails with an error, it refuses. Refusing on error is **fail-closed**; allowing the work anyway is **fail-open**. Money and permission paths fail closed, because fail-open turns every outage into free work or open access. Fail-open fits only paths where staying available matters more than a wrong answer, such as recommendations or a non-critical cache.
- [ ] **Server-side prices.** If users pay or spend quota for an operation: compute the price on the server from a versioned price list, store the quote with an expiry, and let the client send only its `quote_id`. Never trust an amount the client sends. If a quote must travel through the client, sign it with a server key (an HMAC or a digital signature) and check its expiry and single use; anyone who edits a quote can recompute a plain hash.
- [ ] **Database constraints.** If balances, quotas or states are stored: back the application checks with database constraints, such as `CHECK (available >= 0 AND reserved >= 0)` and a constraint on the allowed states. A bug in application code then fails loudly instead of creating a negative balance.

## 2. Trust boundaries and isolation

**Plain meaning:** every ID, path, file name or URL from outside a boundary is hostile until checked.

- [ ] **Tenant scoping.** If the system serves more than one tenant (customer, team or workspace): filter every read, update, delete and join by the tenant from the verified session, including foreign-key and unique-key lookups. Never take the tenant from the request body or query string. One missing filter lets a guessed ID read another tenant's data (an insecure direct object reference, IDOR).
- [ ] **Separate credential channels.** If the system accepts both cookie sessions and bearer tokens: authenticate each request through exactly one channel, never accept a session ID as a bearer token, and run the cross-site request forgery (CSRF) check on every request authenticated by cookie. Browsers attach cookies to cross-site requests automatically, so no cookie path may skip that check. Allow high-sensitivity actions, such as charges and password changes, only on the channel a person uses directly (in a web app, the browser's cookie session with its CSRF check), never on a bearer token that scripts or agents hold.
- [ ] **Revocation and caches.** If auth state (tokens, sessions, permissions) is cached: make sure a revoked token cannot come back. If a request reads the token's state from the database just before the revocation and writes it to the cache just after, the revoked token works again. This is a known cache-aside race; leases ([Scaling Memcache at Facebook](https://www.usenix.org/conference/nsdi13/scaling-memcache-facebook)) and version fields (Meta, [Cache made consistent](https://engineering.fb.com/2022/06/08/core-infra/cache-made-consistent/)) are the classic fixes. Start with the simplest option that fits:
  - Small projects: use short-lived access tokens that carry a per-user `token_version`, which revocation increments and which the refresh step and sensitive operations compare with the database; revocation then takes effect within one token lifetime. Or do not cache auth state at all, and let sensitive operations read the database.
  - With a cache: on revocation, write a tombstone (a cache entry that marks the token as revoked) whose time-to-live (TTL) is at least the longest delay between reading the database and writing the cache; the most conservative TTL is the token's remaining lifetime. Compare the per-user `token_version` before every cache refill, atomically (for example in a Redis Lua script). On Redis Cluster, keep all keys of one script in one hash slot by using hash tags.
- [ ] **Long-lived connections.** If the system keeps server-sent events (SSE) or WebSocket connections open: re-validate the token on each connection periodically (for example every 30–60 seconds), and give every connection a maximum lifetime. A pub/sub revocation message only speeds this up: a node that is disconnected when the message is published never receives it.
- [ ] **Local file access.** If the system reads or writes local files under names or paths that users influence: confine access with a directory-handle API that refuses to escape its root, such as Go `os.Root` or Linux `openat2` with `RESOLVE_BENEATH` and `RESOLVE_NO_SYMLINKS`. String checks on the path fail when a symlink is swapped in between the check and the open (a time-of-check to time-of-use, or TOCTOU, race). Plain `openat` is not enough either: it still follows `..` and symlinks in intermediate path components.
  - Know what remains. The [`os.Root` documentation](https://pkg.go.dev/os#Root) states that it does not stop crossing file systems, Linux bind mounts, `/proc` files or Unix device files. Hard links to files outside the root also get through.
  - Use a Go release that includes the 2026 fixes for a Unix symlink escape ([GO-2026-4970](https://pkg.go.dev/vuln/GO-2026-4970)) and a Windows junction escape ([GO-2026-6604](https://pkg.go.dev/vuln/GO-2026-6604)) in `os.Root`.
  - Such an API is an [in-process path guard](harness.md#guardrails-versus-hard-boundaries), not an OS sandbox. Untrusted content also needs OS-level isolation.
- [ ] **Worker storage keys.** If workers report where they stored their output: accept a reported storage key only if it equals the key assigned to that job. Otherwise a worker, or a forged report, can obtain a presigned URL for another tenant's object.
- [ ] **Production configuration.** If the system runs in production: refuse to start with default or placeholder secrets, and keep admin and storage ports off the public network. Default secrets ship with the code, so anyone who reads the code can use them.

## 3. Concurrency, lock order and idempotency

**Plain meaning:** any request can arrive twice, any worker can stall halfway, and any two operations can collide.

- [ ] **No second connection inside a transaction.** If code runs a database transaction: send every statement of that unit of work through the transaction's own connection.
  - A statement sent through the outer handle runs outside the transaction. It cannot see the transaction's uncommitted writes, and its own writes do not roll back with it.
  - If it waits on a row lock the transaction holds, it blocks until a lock timeout fires, or forever if none is set. Under load, every pooled connection can end up held by a transaction that waits for a second connection, and the whole pool stalls.
  - Go example (GORM): inside `db.Transaction(func(tx *gorm.DB) error { … })`, use only `tx`, never `db`. The Go documentation warns that non-transaction calls made during a transaction run outside it, can see inconsistent data and can even deadlock ([Executing transactions](https://go.dev/doc/database/execute-transactions)).
- [ ] **Lock order.** If a transaction locks rows in more than one table: follow one global lock order on every code path, for example `orders -> payments -> inventory -> audit_log`, and record it in the contracts. Lock several rows of one table in a fixed order (`ORDER BY id`). Two paths that take the same locks in opposite order deadlock under load.
- [ ] **Leases and fencing.** If background workers claim jobs: give each claim a lease with its own `lease_token`.
  - Decide "not expired" with the database's `now()`, never with the worker's clock; worker clocks drift and worker processes pause.
  - Make heartbeat, complete and fail conditional updates (`WHERE id = ? AND lease_token = ? AND lease_expires_at > now()`). When 0 rows are updated, the lease is lost: return 409 and stop the work.
  - A random token is enough for that compare-and-set on the job row. Use a monotonically increasing token (a fencing token) only when downstream storage must reject stale writes by itself (Kleppmann, [How to do distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)).
  - Send heartbeats at intervals of at most one third of the lease duration (author's working value).
  - Put the lease or attempt ID into every output storage key, so a stale worker that still holds an old presigned upload URL cannot overwrite the result of the worker that took over.
- [ ] **Reaper** (a background job that returns expired jobs to the queue). If expired jobs are reclaimed: lock them with `FOR UPDATE SKIP LOCKED`, and in the same transaction re-check expiry and `lease_token` in the `WHERE` clause of the `UPDATE`, so a job whose lease was just renewed is not reclaimed. PostgreSQL documents `SKIP LOCKED` as suited to queue-like tables, not to general queries ([SELECT](https://www.postgresql.org/docs/current/sql-select.html)), and under Read Committed it re-checks a concurrently updated row against the `WHERE` clause before locking or updating it ([transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)).
- [ ] **Lost updates.** If several writers (people or workers) can update the same records:
  - Update only the requested fields. Reading a row, changing one field and saving the whole row writes stale values back, for example rolling back a result a worker has just stored. This is the lost-update anomaly (Berenson et al., [SIGMOD '95](https://www.cs.umb.edu:443/~poneil/iso.pdf)), and a transaction under Read Committed does not prevent it. Go example (GORM): `Save` writes every column; `Select` with `Updates` writes only the named ones ([GORM docs](https://gorm.io/docs/update.html)).
  - When an update depends on a value read earlier, use optimistic locking (`WHERE id = ? AND version = ?`, or HTTP `If-Match` with an ETag), and return 409 or 412 on a conflict.
  - Change counters with atomic expressions (`SET n = n + 1`).
- [ ] **Outbound idempotency.** If the system calls a paid or side-effecting external API, such as a model provider or a payment provider:
  - Claim the task and commit that claim (a lease) before you call the external API. Never make a network call inside a database transaction; the transaction would hold a connection and row locks for as long as the provider takes.
  - Send one stable idempotency key per logical operation and reuse it on every retry, with exponential backoff and jitter (Stripe's [post on idempotency](https://stripe.com/blog/idempotency); AWS, [Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)).
  - If the provider offers neither an idempotency key nor a status lookup, retry with backoff only when the call clearly was not processed (429, overload). When the outcome is unknown (timeout, disconnect), do not resend: reconcile against the provider's usage or billing reports first, or mark the call failed and hand it to a person.
- [ ] **Staged uploads.** If users upload files: accept uploads only into a size-limited staging area, never directly at the canonical key (the permanent location the app serves from). [Blueprint 3](blueprints.md#blueprint-3-critical-sequence) shows the sequence.
  - Stream the staged object on the server and validate the full SHA-256, the real size and the magic bytes.
  - Bind the copy to the validated bytes: the object copied to the canonical key must be exactly the bytes you validated. On S3-compatible storage with a versioned staging bucket, validate one VersionId and copy that same version; a re-upload creates a new version. Otherwise copy first to a key only the server can write, and validate that copy. An ETag check does not bind the bytes: on S3 and many compatible stores the ETag is often an MD5 of the data, and an uploader can make two different files with the same MD5. Without a binding, a client can re-upload to staging between validation and copy.
  - Keep the canonical key out of reach of the original upload credential, so the client cannot overwrite it later.
  - For images, check the dimensions before decoding, then re-encode. Magic bytes alone stop neither polyglot files nor decompression bombs.
  - Serve stored files with a fixed `Content-Type` and `X-Content-Type-Options: nosniff`, so the browser does not guess a type from the content. Serve inline only inert types that the server chose, such as raster images it re-encoded. Serve everything else, including SVG and HTML, with `Content-Disposition: attachment`, or from a separate cookieless domain with `Content-Security-Policy: sandbox`: with its correct type, an SVG or HTML file still runs its script when opened directly.

## 4. Bounded resources

**Plain meaning:** every input, download, query and job has a hard limit and a deadline.

- [ ] **Request and upload limits.** If the system accepts requests or uploads: set hard limits on JSON body size, upload size (for example the `content-length-range` condition of an upload policy), the length of batch ID lists and the page `limit`. One unbounded field is enough to exhaust memory.
- [ ] **Downloads from user-supplied URLs.** If the system fetches a URL that a user supplied:
  - Allow only `http` and `https`. Stream the body in chunks up to a maximum byte count; never read it whole into memory.
  - Block server-side request forgery (SSRF): resolve the name first, then allow only globally routable unicast addresses instead of listing what to block. This rejects loopback, private and link-local addresses (including the cloud metadata address 169.254.169.254), and also ranges a blocklist often misses, such as 100.64.0.0/10, 0.0.0.0/8, multicast, broadcast and reserved ranges. For IPv6 forms that embed an IPv4 address (for example `::ffff:0:0/96`, `64:ff9b::/96`, `2002::/16`), extract the IPv4 address and check it too. Use the IANA special-purpose address registries or a maintained library.
  - Connect to the address you vetted, so a second DNS answer cannot redirect the request (DNS rebinding).
  - Re-check every redirect the same way, and cap the number of redirects.
  - Where possible, send these requests through an egress proxy with a domain allowlist.
- [ ] **Deadlines.** If the system runs subprocesses, HTTP calls, database queries or background jobs: give each call an absolute deadline, and give the whole job one too. On timeout, kill the subprocess's whole process tree, not only the direct child; a child it started, such as a converter launched by a wrapper script, otherwise keeps running past the deadline. Start the subprocess in its own process group (a job object on Windows) and kill the group. Go example: also set `cmd.WaitDelay`, so `Wait` returns even if a grandchild keeps the output pipes open. Then stop the lease heartbeat, so the job can be reclaimed.
- [ ] **Query volume.** If list or detail endpoints read from a database: avoid N+1 queries (one extra query per item), read only the latest version of history rows (for example with PostgreSQL `DISTINCT ON`) instead of loading every version, and throttle high-frequency writes such as `last_used_at` updates. These costs grow with the data, so they pass small tests and fail in production.
- [ ] **Rate limits.** If the system has login, password hashing, redemption codes or long-lived connections: give each its own rate limit and concurrency gate, for example per account for login and per tenant for SSE connections. Password hashing (bcrypt, Argon2) is slow on purpose, so unthrottled login attempts become a CPU attack.

## 5. Contracts and module boundaries

**Plain meaning:** parts talk only through written contracts, so one failure does not cascade and parallel agents do not collide.

- [ ] **Single source of truth.** If a schema crosses a boundary (frontend and backend, services, languages): define API schemas, error codes, state enums and worker payloads in one place, and generate or check every copy against it. Two hand-kept copies of an enum drift apart, and one side then sends a state the other cannot handle.
- [ ] **No silent lies.** If a request asks for something the system does not support yet (an input type, an option): implement it or reject it with a clear error. Never substitute placeholder data and report success; a fake success hides the gap from users and from tests.
- [ ] **Internal and public endpoints.** If services talk over a private network while browsers reach storage from outside: keep the internal endpoint apart from the public endpoint used to sign URLs for the browser. A presigned URL (for example with AWS Signature Version 4, SigV4) is signed for one host, so a URL signed for an internal hostname does not work in the browser.
- [ ] **Identifiers are data.** If user-controlled identifiers, such as `file_key` or `slug`, reach the file system or a command line: treat them as data only. Never join them into file paths or shell commands; map them to server-generated paths, and pass command arguments as a list, not as one shell string. Then `../` or `;` inside an identifier cannot reach another file or start another command. Also keep a user value from being read as an option, such as `--upload-pack=<command>` passed to git: reject values that start with `-`, or end option parsing before them with `--`, or with the tool's own marker where `--` means something else (git uses `--end-of-options`).

## 6. Observability and recovery

**Plain meaning:** every system fails; mature ones differ in how quickly they locate the fault and recover safely. Changes roll out in stages and can be reversed. Set concrete time targets from the service's service level objectives (SLOs), not from this checklist.

- [ ] **Sanitised errors.** If the system serves HTTP: return only a generic error code and a `request_id` in a 500 response, never raw SQL or a stack trace, which show an attacker the schema and the code paths. Write the full error, with the same `request_id`, to structured logs.
- [ ] **Conflicts and retries.** If the API has unique keys or accepts idempotency keys: return 409 for a plain unique-key conflict. Store a hash of the request with each idempotency key, so a client that retries after a timeout gets the original answer instead of an error. Answer a repeated key as follows:
  - same payload, original request completed: replay the original response;
  - same payload, original request still in progress: return 409 with `Retry-After`, or wait and then replay;
  - different payload: reject it with 422 or 409. AWS also rejects a reused key with different parameters ([Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)).
- [ ] **Audit log.** If the system moves money or allows privileged actions: record each money movement and privileged action (charges, refunds, manual balance adjustments, permission changes) in an append-only audit log.
  - A log stored next to the data it audits can be tamper-evident at best. Restrict write access to it, hash-chain the entries, and periodically anchor the chain-head hash in external append-only or write-once (WORM) storage.
  - Send permission denials (403) to structured logs with aggregation and rate limits, not to the audit log; otherwise an attacker can flood the log and amplify writes and lock contention.
- [ ] **Shutdown and migrations.** If the system runs workers or schema migrations: on a shutdown signal (`SIGTERM`), stop claiming new work, then finish or safely hand back the work in progress. Make migrations idempotent and run them under a lock (for example a PostgreSQL advisory lock), so two instances that start together do not both apply them.
- [ ] **Safe change.** If the system runs in production: roll out configuration changes, deploys and feature flags in stages, check each stage before the next, and keep each change reversible.
- [ ] **Error-path tests.** If code handles errors it detects, such as failed writes, timeouts or partial responses: test those handling paths, not only the success path. Inject each error and check what the code does next.
- [ ] **Frontend resilience.** If the system has a browser frontend: after a reload, authentication and CSRF state recover without manual steps, and background events (SSE) never overwrite drafts the user has not saved.

## Concept map for Learn mode

The author's suggested learning order has three groups, from the concepts used most in production to advanced topics. In Learn mode, explain one concept at a time in the format defined in [SKILL.md](../SKILL.md#learn-mode). Each entry names the checklist item that applies the concept.

### Group 1: transactions, idempotency and state safety (used most in production)

1. **Idempotency keys**: stop double charges and duplicate orders caused by double clicks and by retries after timeouts. Checklist: [invariant 3](#3-concurrency-lock-order-and-idempotency), Outbound idempotency; [invariant 6](#6-observability-and-recovery), Conflicts and retries.
2. **Two-phase holds (reserve, settle, refund) and no dual writes (an outbox, or a queue in the same transaction)**: a charge and its work succeed or fail together. Checklist: [invariant 1](#1-money-and-state-conservation), Two-phase hold and Charge and job together.
3. **Optimistic and pessimistic locking, and partial updates**: stop ordinary edits from overwriting state that background work wrote (lost updates). Checklist: [invariant 3](#3-concurrency-lock-order-and-idempotency), Lost updates.
4. **Global lock order and connection-pool self-deadlock**: one global lock order greatly reduces deadlocks caused by inconsistent lock order, and keeping a transaction on its own connection avoids connection exhaustion from a transaction deadlocking itself. Checklist: [invariant 3](#3-concurrency-lock-order-and-idempotency), Lock order and No second connection inside a transaction.
5. **Fail-closed and fail-open**: on an error, refuse safely (money, permissions) or stay available (recommendations, non-critical caches). Checklist: [invariant 1](#1-money-and-state-conservation), Fail-closed.

### Group 2: queues, leases and coordination (systems with background workers)

6. **A queue table read with `FOR UPDATE SKIP LOCKED`, or a separate broker (Kafka, RabbitMQ)**: when a table in the same database is enough, and when a broker is worth its extra moving parts. Checklist: [invariant 1](#1-money-and-state-conservation), Charge and job together; [invariant 3](#3-concurrency-lock-order-and-idempotency), Reaper.
7. **Leases, heartbeats and fencing tokens**: stop a "zombie" worker, paused by garbage collection or cut off by a network partition, from overwriting newer results. Checklist: [invariant 3](#3-concurrency-lock-order-and-idempotency), Leases and fencing.
8. **Reapers, and exponential backoff with jitter**: reclaim expired work safely, and keep retries from arriving all at once (a thundering herd). Checklist: [invariant 3](#3-concurrency-lock-order-and-idempotency), Reaper and Outbound idempotency.
9. **Cache consistency and revocation races (cache-aside, tombstones, atomic check-and-set)**: why a value that was just revoked or updated can be refilled by a stale read. Checklist: [invariant 2](#2-trust-boundaries-and-isolation), Revocation and caches.

### Group 3: security boundaries, uploads and resilience (advanced topics)

10. **Staged uploads (staging area, validation of SHA-256 and type, canonical copy)**: defend against oversized files, disguised file types and overwrites through a reused upload credential. Checklist: [invariant 3](#3-concurrency-lock-order-and-idempotency), Staged uploads.
11. **Internal and public network topology, and presigned URLs (SigV4)**: why a URL signed for a container-internal hostname does not work in a browser on the public network. Checklist: [invariant 5](#5-contracts-and-module-boundaries), Internal and public endpoints.
12. **Directory-handle path guards and TOCTOU**: use directory-handle APIs (Go `os.Root`, Linux `openat2` with `RESOLVE_BENEATH`) to greatly reduce symlink traversal and TOCTOU risk; see the [Go docs](https://pkg.go.dev/os#Root) for the limits. Checklist: [invariant 2](#2-trust-boundaries-and-isolation), Local file access.
13. **Backpressure, rate limits and graceful shutdown**: keep the system standing under overload and through restarts. Checklist: [invariant 4](#4-bounded-resources), Rate limits and Deadlines; [invariant 6](#6-observability-and-recovery), Shutdown and migrations.
