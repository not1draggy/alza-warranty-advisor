# Warranty Advisor AI

Answers one question in five seconds: **should I buy this extended warranty?**
The interface and everything the customer reads are in Slovak; the evidence it
works from is mostly English and is translated on the way out.

The customer types a product and the price of the extension. The system finds
public repair information for that model, works out what repairs are likely to
cost after the manufacturer's warranty ends, and compares that against the price
of the extension — showing its sources and its uncertainty.

```
Samsung 75NU8000  ·  +3 roky  ·  65,70 €

  Oplatí sa — opravy zvyčajne stoja viac
  21 % šanca na opravu · 152 € očakávané výdavky · 66 € predĺženie

  Najčastejšie: porucha podsvietenia, zvyčajne 280 €  [samsung.com] [ifixit.com]
  Spoľahlivosť 72 % · 9 zdrojov na 5 webstránkach
```

---

## Quick start

```bash
cp .env.example .env          # add ANTHROPIC_API_KEY and TAVILY_API_KEY
make up                       # docker compose up --build -d
```

### In the browser, with nothing installed

*Code → Codespaces → Create codespace* runs the whole stack on GitHub's
infrastructure. `.devcontainer/setup.sh` prepares `.env` on first boot. Fill in
your provider keys, run `docker compose up --build -d`, and open the forwarded
port 3000.

### How the browser reaches the API

The web app calls the API on **its own origin**, at `/api/v1/…`, and the Next.js
server forwards those requests over the private network between the containers
(`next.config.mjs`). Only port 3000 has to be reachable, no cross-origin request
is involved, and the image carries no environment-specific address — which is
what makes the same build work locally, in a codespace, and in production.

Set `NEXT_PUBLIC_API_URL` only if you want the browser to call an API on a
different host; that origin then has to appear in `CORS_ORIGINS`.

* Web app — <http://localhost:3000>
* API docs — <http://localhost:8000/docs>
* Health — <http://localhost:8000/api/v1/health>

The stack starts without any provider keys. In that state it reports honestly
that it cannot produce an estimate rather than inventing one.

`GET /api/v1/capabilities` reports what the providers are actually doing, not
just whether a key string is set — a key that is present but rejected leaves
`llm.status: "failing"` with the provider's own message, and `analysis_available`
false, so the form is disabled instead of inviting an analysis that cannot
succeed. A transient outage is reported but does not disable anything, because it
clears on its own.

### Minimum useful configuration

| Variable | Why it matters |
| --- | --- |
| `ANTHROPIC_API_KEY` | Product identification, evidence extraction, wording |
| `TAVILY_API_KEY` | Web search (or `SERPAPI_API_KEY`, or Google Programmable Search) |
| `OPENAI_API_KEY` | Embeddings for vector retrieval; without it retrieval falls back to keyword matching |
| `SECRET_KEY` | Signs access tokens — set a real value in production (`openssl rand -hex 32`) |

---

## How an analysis is produced

```
  guard ─▶ cache ─▶ identify ─▶ classify ─▶ plan queries ─▶ search ─▶ verify
                                                                        │
    persist ◀─ compose ◀─ quantify ◀─ analyse components ◀─ store + retrieve
```

Classification comes before anything else is asked, because it decides which
components exist: a washing machine is never asked about its display panel, and
an OLED television is never asked about a backlight it does not have.

| Stage | What happens | Where |
| --- | --- | --- |
| **Guard** | Rejects input that reads like an instruction rather than a product name; sanitises retrieved text before it reaches any prompt | `agents/guard.py` |
| **Cache** | An identical (product, term, price, currency) request within the TTL is served from the stored analysis | `services/repository.py` |
| **Identify** | Manufacturer, model, category, release year, aliases, and a calibrated identification confidence | `agents/identify.py` |
| **Search** | 4–7 generated queries fanned out across every configured provider, de-duplicated by canonical URL | `agents/evidence.py`, `services/search/` |
| **Verify** | Deterministic source classification and scoring; low-quality domains are dropped and no single site may supply more than three pages | `services/source_quality.py` |
| **Retrieve** | Documents are chunked, embedded and stored once; retrieval is pgvector cosine similarity with a keyword fallback | `services/rag.py` |
| **Classify** | Category and build technology, which decide what the product is even made of. Deterministic keyword pass first; the model only when that cannot place it | `agents/classification.py` |
| **Components** | For every part the product has: how it fails, how likely, how bad, what a repair costs. Any of these may come back unknown | `agents/component_analysis.py`, `agents/components.py` |
| **Quantify** | Risk built up from the components, repair economics, confidence, verdict | `agents/component_risk.py`, `agents/repair.py`, `agents/risk.py`, `agents/confidence.py` |
| **Compose** | Plain-language wording over numbers it is not allowed to change; the headline comes from the verdict and every figure is verified before display | `agents/composer.py`, `agents/verification.py` |

The streaming endpoint emits each stage as a Server-Sent Event, so the UI shows
real progress instead of a spinner.

### Components, and what a product is made of

`agents/components.py` holds an architecture map — which parts a television, a
washing machine or a laptop actually has, and how much of the product each one
takes with it when it fails. It is a statement about how things are built, not a
data source: it carries no claim about failure rates or repair prices, and every
number still comes from evidence or from an explicitly labelled estimate.

Technology adjusts the map. An OLED panel replaces the LCD one and removes the
backlight entirely, because an OLED panel is its own light source.

### The risk engine

Risk is built from the components rather than handed down as one opaque number.
Each component contributes three terms, all on 0–1:

| Term | Meaning |
| --- | --- |
| likelihood | chance at least one of its failures happens in the window, `1 - Π(1 - w_i)` |
| exposure | typical repair cost against the product price (or a 500 reference) |
| severity | the worst severity recorded on any of its failures |

```
component_risk = 0.45·likelihood + 0.30·exposure + 0.25·severity
risk           = 100 · Σ(component_risk · weight) / Σ(weight)
```

`weight` is how critical the part is, so a dead panel counts for more than a dead
speaker. `coverage` reports what share of the weighted product the score rests on.

### The mathematics

Every number the customer sees comes from these formulas, which live in
`backend/app/agents/risk.py` and are covered by tests:

| Quantity | Formula |
| --- | --- |
| Probability of failure *i* over *n* years | `1 - (1 - p_i)^n` |
| Probability of any failure | `1 - Π(1 - w_i)` |
| Expected repair spend | `Σ w_i × typical_i` |
| Average repair, given one happens | `expected / P(any failure)` |
| Worst case | `max(maximum_i)` — the most expensive single repair |
| Break-even probability | `warranty_price / average_repair` |
| Risk score (0–100) | `100 × (0.50·likelihood + 0.30·exposure + 0.20·severity)` |

Failure modes are treated as independent. That is the conservative choice:
correlated failures would raise the joint probability, so the model never
overstates the case for buying the warranty.

### Unknown is not zero

This is the rule the whole design turns on. A missing figure is reported as
unknown at every layer, because 0 is a claim — that the failure never happens and
the repair is free — and it is the strongest claim available, made on the weakest
possible basis. A product nobody knows anything about used to come back as
`0/100`, `0 €`, *low risk*, which reads as "this is safe to own".

* `annual_probability` and `cost` are nullable on every failure. A model returning
  0 is read as "it had nothing" and stored as `None` (`agents/component_analysis.py`).
* The risk score is `None` when too little of the product is measured, and the UI
  shows *Nevieme určiť* with no meter — a bar at zero would read as "no risk".
* Economics fields are all optional; the API returns `null`, and the interface
  renders an em dash rather than a figure.
* The `analyses` table allows NULL for the same columns, so the storage layer
  cannot reintroduce the zero (`0002_unknown_is_not_zero`).
* Components with no data are still listed, under a heading saying plainly that
  their absence is not evidence of reliability.

### Never inventing data

* Extraction may only use text present in the retrieved evidence.
* Every displayed value carries an origin — `sourced`, `derived` or `estimated`
  — and the UI labels it.
* A citation index the model cannot support downgrades that value to `estimated`
  automatically (`agents/extraction.py`).
* Absurd outputs are clamped: annual probability caps at 0.35, cost ranges are
  reordered rather than trusted blindly, zero-cost entries are dropped.
* A provider failure is never reported as missing evidence. A rejected key, an
  unknown model name and an outage each get their own reason
  (`core/errors.py: ProviderReason`), the verdict becomes `service_unavailable`
  rather than `insufficient_evidence`, and the exact provider message is shown so
  it can be acted on.
* With no usable evidence the answer falls back to an estimate for the product
  *class* (`agents/estimate.py`). Every value it produces is `estimated`, carries
  no citation, drives the evidence level to `modelled`, is capped below the
  low-confidence boundary, and is introduced by a banner saying so. When even that
  yields nothing, the verdict is `insufficient_evidence` and no figures are shown.
* The verdict headline is derived from the computed decision, so the wording can
  never contradict the recommendation.
* Every monetary amount and percentage in the generated wording is matched against
  the values the pipeline computed; an unsupported figure discards the whole
  narrative in favour of a deterministic one (`agents/verification.py`). The check
  reads Slovak number formatting — "1 280,50 €", including a non-breaking space —
  so a correctly written figure is never mistaken for an invented one.

---

## Repository layout

```
backend/
  app/
    agents/       identification, evidence, extraction, risk, confidence, composer, guard, orchestrator
    api/v1/       analysis (sync + SSE), history, products, auth, health
    core/         settings, structured logging, typed errors, rate limiting, security
    db/           SQLAlchemy models, async session
    schemas/      request/response contracts
    services/     LLM router, search router, embeddings, RAG store, cache, repository
  alembic/        migrations (pgvector extension + HNSW index)
  tests/          294 tests
frontend/
  src/app/        routes: analysis, history
  src/components/ verdict, detail panels, SVG charts, form, progress
  src/lib/        typed API client, SSE reader, formatting
```

### Data model

`Product` ← `FailureMode` ← `RepairCostEstimate` / `FailureModeCitation` → `Source`
← `Document` ← `DocumentChunk` (embedding). `Analysis` stores both the normalised
outcome columns and the rendered payload, so a cache hit is a single row read.
`SearchHistory` links a user or an anonymous session id to an analysis.

---

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/analyses` | Run an analysis and return the result |
| `POST` | `/api/v1/analyses/stream` | Same, as Server-Sent Events (`stage`, `result`, `error`) |
| `GET` | `/api/v1/analyses/{id}` | Fetch a stored analysis |
| `GET` | `/api/v1/history` | Recent searches for a user or anonymous session |
| `GET` | `/api/v1/products` | Search products the system already knows |
| `GET` | `/api/v1/products/{id}` | Known repair profile for a product |
| `POST` | `/api/v1/auth/register` · `/login` · `GET /me` | Optional accounts for durable history |
| `GET` | `/api/v1/health` · `/ready` · `/capabilities` | Liveness, readiness, provider state and the last provider fault |

Errors share one envelope:

```json
{ "error": { "code": "unsafe_input", "message": "…", "request_id": "…" } }
```

---

## Development

```bash
make setup      # backend venv + frontend node_modules
make test       # pytest with coverage
make lint       # ruff, mypy, eslint, tsc
make dev-api    # uvicorn on :8000
make dev-web    # next dev on :3000
```

Tests run against SQLite with fake LLM and search providers, so no external
service or API key is needed. The model layer declares SQLite variants for the
JSONB and pgvector columns; migrations are additionally applied against real
PostgreSQL + pgvector in CI.

---

## Security

* Input is normalised and screened for prompt-injection and SQL-injection shapes
  before it reaches a model or the database.
* Retrieved web content is treated as untrusted data: role markers are stripped,
  instruction-shaped text is redacted, and prompts state that evidence is data.
* Redis-backed fixed-window rate limiting, with an in-process fallback so a cache
  outage degrades throughput rather than removing protection.
* Passwords are hashed with bcrypt; access tokens are signed JWTs.
* Secrets are read from the environment only, are never logged, and
  `/capabilities` reports provider names without keys.
* Both containers run as unprivileged users; security headers are applied by the
  API middleware and by Next.js.

---

## Integrating into a product page

The analysis endpoint is self-contained — product string, term, price, currency
in; verdict, economics and citations out. A product page can call it directly and
render the verdict headline plus `economics.expected_repair_cost`, or embed the
streaming endpoint for the full breakdown. `session_id` is optional and only
drives history.
