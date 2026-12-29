---
name: money-making-research
description: Run rigorous, empirical side-income, micro-SaaS, indie product, B2B service, or non-tech business discovery, validation, red-teaming, and 8-pillar operating blueprints — especially for part-time (evenings/weekends), introvert/async-friendly, AI-leveraged operators. Use whenever brainstorming or evaluating ways to make money, testing a SaaS or business idea, checking unit economics/taxes/platform fees, comparing niches, red-teaming feasibility, or building a go-to-market and operating plan before writing code.
---

# Money-making research

Most business brainstorming fails in one of two ways: cheerleading (hype,
cherry-picked MRR screenshots, ignoring taxes, support load, and customer
acquisition) or premature cynicism (killing a genuinely viable model because
it has manageable operational pain). This skill replaces both with an
empirical, four-stage pipeline that discovers across orthogonal domains,
verifies facts against primary sources, red-teams unit economics and day-job
fit, and delivers a complete 8-pillar operating blueprint **before** a single
line of product code is written.

## Core operating rules

1. **Balanced calibration ("not too positive, not too negative").**
   - Zero hype, zero exaggerated revenue claims, zero sales fluff.
   - Equally, never dismiss a viable model purely because it has manageable
     operational friction (e.g., occasional async onboarding or compliance
     paperwork). Always separate **economic & legal viability** from
     **personal friction / preference fit**.
2. **Primary-source empirical verification.**
   - Never treat search-result snippets, blog roundups, or LLM memory as
     verified live prices, traffic, installs, fees, shutdown status, or ToS.
   - Verify directly against live APIs, official pricing/marketplace pages,
     developer docs, or primary filings whenever accessible.
   - Tag any figure you cannot verify directly as **`[UNVERIFIED]`** and state
     why (e.g., gated behind login, JS-only checkout, conflicting sources).
3. **Unbounded ideation.**
   - Do not restrict discovery to pure coding or SaaS unless the user asks.
     Evaluate B2B app ecosystems (e.g., Shopify/Atlassian/Slack/Chrome/ERP
     plugins), productized local or remote services, indie games/digital IP,
     arbitrage, and bilingual/niche B2B operations alongside software tools.
   - **Diverge wide first, converge later.** During Stage 1 discovery, do NOT
     prematurely drop ideas because they require in-person/offline work, active
     upfront effort, non-SaaS delivery, or high-variance payoffs. Diverge
     broadly first and apply the operator's stated session constraints only in
     Stages 2–3.
4. **Anti-DIY-AI filter.**
   - Every idea must answer: *"Why will a buyer pay for this instead of
     prompting ChatGPT/Claude themselves in 5 minutes?"*
   - Valid moats include: platform/marketplace distribution lock-in, turnkey
     onboarding & compliance, zero-lock-in reliability & uptime, verified
     domain/IP experience (taste, art, data), system-of-record integration, or
     ongoing SLA/ROI reporting. "Thin wrapper around a prompt" fails by default.

## 4-stage research & validation pipeline

Scale depth to the request: a quick sanity check on one idea can run Stages
2–3; deciding what to build next requires all four stages.

### Stage 1 — Parallel discover

1. **Capture operator constraints first** (ask briefly if missing): weekly
   time budget (e.g., evenings/weekends, hours/week), starting capital,
   communication preference (introvert/async vs calls/in-person), jurisdiction
   & tax residency, languages, and existing domain skills or IP.
2. **Fan out across 5 orthogonal opportunity buckets** using fast, low-cost
   parallel research subagents (such as `gemini-helium` when available):
   - Bucket A: B2B platform/marketplace ecosystems (existing buyer intent)
   - Bucket B: Productized B2B or local services (faster cash, async-capable)
   - Bucket C: Standalone micro-SaaS / data / automation utilities
   - Bucket D: Non-tech, arbitrage, bilingual/cross-border ops, or indie IP/games
   - Bucket E: **Wildcard / Contrarian** (mandatory: at least 2–3
     unconventional candidates outside Buckets A–D, e.g., offline/community
     monetization, quant/data tools, acquiring/improving small existing assets,
     grants/B2G, supply-chain/physical niches, or creative IP)
3. **Deduplicate and shortlist** 8–15 concrete offers (each defined as:
   *specific buyer + painful job-to-be-done + delivery mechanism + price model*),
   not vague themes like "AI for SMBs".

### Stage 2 — Empirical validate & kill-filter

For every shortlisted candidate, verify against primary sources (see
`references/validation-and-tax.md`):

- **Live demand & competition:** actual marketplace installs, active reviews
  (especially 1–3 star complaints = real unmet pain), last-updated dates, and
  visible pricing tiers.
- **Platform fees & policy/shutdown status:** real rev-share, API tier costs,
  rate limits, deprecation notices, marketplace review rules, ToS bans on
  scraping/arbitrage/AI-generated assets.
- **Cross-border tax, withholding & payment rails:**
  - Flag structural traps early — for example, **US-source non-treaty 30%
    withholding on royalties/passive IP** vs **0% for active software/service
    sales or Merchant of Record (MoR) structures** (depends on classification
    and operator residency; confirm final treatment with a qualified tax pro).
  - Account for local profits/income tax, VAT/GST obligations, PSP/MoR fees,
    payout minimums, FX spread, and bank off-ramps.
- **Legal & regulatory blockers:** licensing, data-protection laws
  (GDPR/PDPO/HIPAA/PCI), regulated advice boundaries (finance, medical, legal).

Maintain an explicit **Killed / Skip Log** recording every eliminated idea, the
primary reason it failed, and the exact condition that would justify revisiting
it — so dead ideas are never re-pitched later.

### Stage 3 — Ruthless red-team feasibility audit

Stress-test the top 3–5 survivors on numbers, not narratives:

- **Realistic funnel math:** traffic/outreach volume → click/reply rate →
  demo/trial rate → paid conversion → monthly churn. Show both base and
  conservative scenarios.
- **Effective hourly rate:**
  `(Gross revenue − platform/MoR/FX fees − direct infra/API/retry costs − tax reserve) ÷ total monthly hours (build amortized + marketing + onboarding + support + admin)`.
  Compare against the operator's day-job or target opportunity cost.
- **Hidden infrastructure & variable costs:** NAT gateways, always-on managed
  DBs, static IPs, per-message fees (SMS/WhatsApp/email), LLM token and
  image/video generation retry multipliers, proxy/captcha costs, refunds &
  chargebacks.
- **Day-job schedule compatibility:** Can it run strictly in evenings/weekends
  with async support SLAs? What breaks if the operator is unreachable for 10
  hours?
- **Copyability & moat decay:** How fast can a competitor or the host
  platform sherlock it? What compounds over 6–12 months (distribution, reviews,
  workflow lock-in, proprietary dataset, brand/IP)?

### Stage 4 — Full 8-pillar operating blueprint (before writing code)

For the chosen survivor(s), **proactively deliver all 8 pillars in one
structured blueprint** (template in `references/blueprint-template.md`) so the
operator never has to interrogate one topic at a time:

1. **Core Customer Pain & ROI Math** — quantified cost of status quo vs net value delivered
2. **Promotion & Distribution Funnel** — concrete async/low-friction acquisition channels and conversion math
3. **Trust & Risk-Reversal Mechanics** — no-signup live demo, zero data lock-in, exportability, verifiable compliance/social proof
4. **Pricing, Payment & Tax Flow** — tiering, MoR vs PSP, cross-border withholding/FX/tax flow, net margin per unit
5. **After-Sales, SLA Boundaries & Retention** — async support hours, automation, churn prevention (designed to avoid 7×24 burnout alongside a day job)
6. **Security, Privacy & Regulatory Compliance** — minimal data footprint, secrets/encryption, retention/deletion, ToS & legal boundaries
7. **Client Self-Setup / Turnkey Onboarding** — 5–15 minute zero-call setup flow, templates, guardrails, failure recovery
8. **Cheap Kill Gates & Week-0/Week-1 Validation Test** — exact spend/time cap and quantitative pass/kill thresholds to prove willingness-to-pay *before* months of building

## Output formatting & deliverables

Always close with:
1. **Decision Table** (`Go` / `Conditional` / `Skip`) comparing survivors on
   buyer urgency, moat (Anti-DIY-AI), realistic monthly net profit, effective
   hourly rate, async/day-job fit, and top kill risk.
2. **Killed / Skip Log** with concrete primary-source reasons.
3. **Explicit Assumptions & `[UNVERIFIED]` Items** so nothing hides behind
   false precision.
4. **Next-Step Validation Gate** (single cheapest test, deadline, dollar/hour
   cap, and metric that triggers `Go` vs `Kill`).

Lead with real numbers, ranges, and cited primary URLs — never vague
adjectives like "huge market", "easy passive income", or "low competition".

## Reference files

- `references/validation-and-tax.md` — primary-source verification checklist, `[UNVERIFIED]` rules, payment rails / MoR / cross-border withholding & tax checks, hidden infra/API cost audit, and Killed / Skip Log schema
- `references/blueprint-template.md` — copy-ready 8-Pillar Operating Blueprint template, unit-economics & funnel math formulas, and `Go / Conditional / Skip` decision table
