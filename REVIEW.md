# Self review

A pass over the finished implementation, looking for defects rather than for
things to praise. Everything under *Fixed* was found and corrected in this build;
each carries a regression test.

## Fixed

### 1. Rate-limit scope was caller-controlled (security)

`enforce_rate_limit` declared `scope: str = "api"`. FastAPI turns a plain
argument on a dependency into a **query parameter**, so any caller could send
`?scope=<random>` and land in a fresh bucket on every request — walking straight
past the limit.

Fixed by removing the parameter and fixing the scope inside the function; the
limiter's `scope` is now keyword-only so it cannot be re-exposed by accident.
`tests/test_hardening.py` asserts that no operation in the OpenAPI schema exposes
a `scope` parameter.

### 2. Evidence links dropped on repeat analyses (correctness)

Citations were resolved only against the sources ingested during the current
request. Retrieval is product-scoped and returns passages from earlier runs too,
so on a second analysis of the same product any passage from a previously stored
page produced no `FailureModeCitation` row and left `RepairCostEstimate.source_id`
null. The analysis payload still showed citations, so this only surfaced in the
stored repair profile behind `GET /products/{id}` — quiet data loss.

Fixed with `repository.sources_by_url`, which resolves against the whole store.
The regression test runs two analyses with *different* search results and asserts
the citation rows exist; reverting the fix makes it fail.

### 3. Positional placeholders used as citation identifiers

`Citation.source_id` was set to `f"chunk-{index}"` — a position in a transient
list, not an identifier. It is now the stored source id, falling back to the URL
when a source has no row yet.

### 4. Unbounded growth in the rate-limiter fallback

The in-process window used when Redis is unavailable never pruned its map, so a
prolonged outage turned into a slow memory leak. It now evicts expired entries
past a ceiling and clears entirely under a key-space flood.

### 5. `LIKE` metacharacters unescaped in product search

Not an injection — the query was parameterised — but `%` or `_` in the search
term acted as wildcards, so `?q=%%` returned the entire table. Metacharacters are
now escaped with an explicit `ESCAPE` clause.

### 6. Provider typing was not actually checked

`system` and `output_config` were passed to the Anthropic SDK as bare `dict`s, so
mypy could not verify them against the SDK's overloads. They now use
`TextBlockParam`, `OutputConfigParam` and `JSONOutputFormatParam`; `mypy app`
runs clean and is enforced in CI.

### 7. Frontend: choosing an example discarded the form

The form was remounted via `key`, resetting the price and term the customer had
already typed. It now syncs the product field only.

## Found by running it, not by testing it

The suite was green when the following three were still broken. Booting the real
stack and driving the real UI in a browser is what surfaced them.

### 8. `CORS_ORIGINS` crashed startup (deployment-blocking)

`cors_origins` was typed as `list[str]`. pydantic-settings JSON-decodes
list-typed fields **inside the environment source**, before any validator runs, so
the comma-separated value shipped in `.env.example` and `docker-compose.yml`
raised `SettingsError` and the API never started. Tests never hit it because they
never set the variable.

It is now read as a string and parsed into a list by a property that accepts both
the comma form and a JSON array.

### 9. The wording could contradict the numbers

The composed narrative claimed "well above the 66 EUR the extension costs" while
the panel beside it read €49 expected against a €66 extension — and the headline
said "Worth buying" while the computed verdict was `not_recommended`. The prompt
forbids inventing figures, but nothing enforced it.

Two changes:

* **The headline is no longer written by the model.** It is derived from the
  verdict, so the recommendation and the wording cannot disagree by construction.
* **Every figure in the summary and reasons is verified** against the values the
  pipeline computed (`agents/verification.py`). Any monetary amount or percentage
  that does not match one, within rounding tolerance, causes the whole narrative
  to be discarded in favour of the deterministic template. Bare integers are
  ignored — "3 years" is not a claim about money or risk.

### 10. The sticky header cut the verdict in half

`scrollIntoView` on the result section ignored the sticky header, hiding the
verdict chip and the top of the headline — the two things the customer is meant
to read first. Fixed with `scroll-mt-20`.

### 11. A broken API key was reported as a missing product

Every HTTP status from the Anthropic SDK — 401 for a rejected key, 404 for a
model name the account cannot use, 402 for exhausted credit — was caught in one
`except` and re-raised as "Claude could not be reached". The analysis then ended
at `insufficient_evidence`, whose headline reads *"Nemáme dosť podkladov"*.

So a configuration fault presented as a fact about the product: the customer was
told nothing is known about their television, and whoever had to fix it was
pointed at the network. Searching worked the whole time, which made it look like
the product simply had no repair history.

Each status now maps to its own `ProviderReason`, the router surfaces a
configuration fault ahead of a duller failure from a second provider, and the
verdict is `service_unavailable` — a separate state from having looked and found
nothing. The card names the variable to set and shows the provider's own message.

The same mistake was in `/capabilities`, which reported `configured: true` for a
key that was merely *present*. The interface therefore enabled the form and let
the customer wait out an analysis that could never succeed. The router now
remembers the last outcome — a wrong key is wrong every time, so one observed
failure is enough — and `/capabilities` reports it. A configuration fault
disables the form and names itself; a rate limit or an outage is reported but
changes nothing, since blocking on it would outlast the problem.

### 12. The failure state was cached (found by reviewing #11)

Adding `service_unavailable` in the previous finding introduced a worse bug than
the one it fixed. Every analysis is persisted by request fingerprint with a
seven-day TTL, and the new state went through that path like any other result.

So a customer who hit a rejected key had that failure stored against their exact
request. Fixing the key changed nothing for them: the next identical request was
served the cached failure for a week, and the one obvious way to check whether a
fix had worked was the one guaranteed to say no.

Analyses whose verdict is `service_unavailable` are no longer persisted, cached
or recorded in history — a provider fault says nothing about the product, and the
cache outlives the fault. Pages already fetched are still committed, since they
are worth keeping. Verified by failing with a rejected key, restoring the
provider, and confirming the very next identical request returns a real answer
with `from_cache: false`; a companion test asserts successful analyses are still
cached, so the guard did not disable caching generally.

Reverting the guard makes the regression test fail.

A second, smaller inconsistency from the same change: with no provider configured
at all, the router's fallback raised outside the block that records failures, so
`/capabilities` reported `status: "unknown"` for a state it knew. It is recorded
like any other failure now.

### 13. What a review of the estimate work found

The two findings above were caught by chasing hunches. A proper review of the
same four commits found six more, three of them serious. Worth recording because
they cluster: every one is the estimate being treated as if it were knowledge.

**An estimate deleted what had been learned.** `persist_failure_modes` *replaces*
a product's catalogue — modes whose slug is absent are deleted along with their
prices and citations. Fallback estimates went through it, so one estimate run
permanently destroyed the sourced failure modes an earlier run had recorded. It
would only have shown up later, in `GET /products/{id}`. Estimates are no longer
persisted at all: they are a stopgap for one customer, not something learned.

**Invented numbers could produce a firm "buy it".** `MAX_MODELLED_CONFIDENCE` was
0.35 and `MIN_CONFIDENCE_FOR_RECOMMENDATION` is 0.35, and the check between them
is a strict `<`. A fully modelled answer therefore landed exactly on the boundary
and escaped the softening, so `RECOMMENDED` could be returned off figures that
trace to nothing. `decide_verdict` now refuses `RECOMMENDED` on `MODELLED`
evidence outright, rather than relying on two independently tuned constants
staying in the right order.

**A configuration fault locked the product permanently.** `analysis_available:
false` disables the only interface that can make an LLM call, and the remembered
fault only cleared on a successful one. After a 402 the product stayed dead even
once credit was restored, until the process restarted. The memory now expires.

The rest were smaller: duplicate slugs from the estimate would have collided in
the economics dict and then violated `uq_failure_mode_product_slug`; sorting only
the ends of a cost range left `typical` above `maximum` for an answer like
100/500/200; counting only `sourced` costs made `MODELLED` cover cited answers
with derived figures, so the interface claimed "none of these numbers came from a
source" beside working citation links; the Sources card said every figure traced
to those pages even when the estimate had supplied all of them; and `llm.status`
could never be `"ok"` despite the type saying it could.

`tests/test_review_findings.py` covers these. Writing them caught a further
mistake of my own: the first version of the recommendation test used economics
whose ratio was 1.0, which is `NEUTRAL` regardless, so it passed without
exercising the guard at all.

## Deliberate decisions worth stating

**A labelled estimate rather than a dead end.** When nothing usable is retrieved,
the product used to stop at `insufficient_evidence` and show no figures at all.
That is defensible but not useful: a customer standing at a checkout still has to
decide. It now falls back to `agents/estimate.py`, which asks the model what
typically fails on that *class* of product.

The line this does not cross is presenting a guess as a fact. Every value the
fallback produces is forced to `estimated` and carries no citation, the evidence
level becomes `modelled`, confidence is capped below the low/medium boundary so it
can never read as anything but low, and the verdict card opens with a banner
saying the figures are an estimate and the price should be checked with the
retailer. `tests/test_estimate.py` holds those properties, including that a model
which tries to declare its own value `sourced` is overridden.

`insufficient_evidence` still exists, for the case where the fallback has nothing
to offer either. Hard-coded category baselines remain rejected: the estimate is
reasoned per product class at request time and labelled, not a stored number
masquerading as data.

**Failure modes are treated as independent.** Correlated failures would raise the
joint probability, so independence understates risk. That is the right direction
to be wrong in: the system never overstates the case for buying the warranty.

**No arbitrary page fetching.** Evidence comes from search-provider snippets and
the full text Tavily returns, not from fetching URLs the model chooses. Fetching
arbitrary URLs server-side is an SSRF surface that would need address filtering
and redirect control to do safely; the extra evidence did not justify that here.
It is on the roadmap.

**Worst case is the most expensive single repair,** not the sum of all failures.
Summing would describe a scenario where everything breaks at once, which is not
what a customer means by "worst case".

**The composer sees no evidence.** It receives the finished analysis and rewrites
it in plain language. It cannot introduce a number, and when it returns nothing
usable a deterministic template built from the same figures takes over.

## Known limitations

* Repair prices are not currency-converted. Evidence in another currency keeps
  its own and says so in the note rather than being converted at an uncited rate.
* Labour rates differ widely by country; the estimate reflects whatever markets
  the retrieved sources happen to describe.
* The frontend has no automated tests — it is verified by type checking, linting
  and a production build. A browser test runner is on the roadmap.
* Docker image builds could not be executed in the development sandbox: the
  egress policy returns 403 for Docker Hub's blob CDN. `docker compose config`
  validates locally, and CI builds both images — that job is green, so the
  Dockerfiles are verified, just not from inside the sandbox.
