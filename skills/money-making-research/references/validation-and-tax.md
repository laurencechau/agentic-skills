# Empirical validation, hidden costs & tax checks

## 1. Primary-source verification protocol

| Claim type | Counts as primary evidence | Does NOT count |
|---|---|---|
| Competitor installs / ratings / reviews | Live marketplace listing (Shopify App Store, Chrome Web Store, Atlassian, Slack, Steam, Etsy, etc.) | Blog "top 10 apps", Twitter/X threads |
| Pricing & free-tier limits | Official `/pricing` page, API docs, marketplace fee schedule | Third-party comparison tables, LLM memory |
| API / platform viability & shutdowns | Official developer changelog, deprecation notices, Terms of Service, live endpoint check | Old tutorials, cached StackOverflow answers |
| Search / market demand | Official keyword/marketplace search counts, public filings, live job/freelance postings, real community threads with timestamps | Generic TAM reports ("$42B by 2030") |
| Tax, withholding & payout rules | Official tax authority guidance (IRS, local revenue dept), PSP/MoR docs, tax treaties | Forum comments claiming "just use X" |

**`[UNVERIFIED]` tagging rule:**
If a live page is blocked, login-gated, JS-rendered without readable output, or
conflicting across sources, record the claim inline as `[UNVERIFIED — <reason>]`
and treat it as a risk/assumption in the decision table rather than a fact.

## 2. Cross-border tax, withholding & payment rails checklist

> **Important boundary:** Always flag these as **structural economic checks**
> and recommend qualified local/international tax verification before signing
> contracts or crossing material revenue thresholds.

- **Income characterization & withholding:**
  - Check whether the operator's residency has a tax treaty with the buyer/platform
    country (for example, US-source payments to non-treaty jurisdictions).
  - Distinguish **royalty/passive IP licensing** (often exposed to **30% US
    statutory withholding** for non-treaty payees, e.g., certain digital asset
    royalties, stock/content payouts, or game store royalties) from **active
    software sales, SaaS subscriptions, or services** (which may face **0% US
    withholding** when performed entirely outside the US — exact classification
    depends on contract terms, W-8BEN/W-8BEN-E forms, and platform setup).
- **Merchant of Record (MoR) vs direct PSP:**
  - **MoR (e.g., Paddle, Lemon Squeezy, Polar):** handles global VAT/GST/sales
    tax remittance and often simplifies cross-border B2C/global SaaS compliance,
    at a higher fee (verify live fee schedule before modeling).
  - **Direct PSP (e.g., Stripe):** lower headline fee, but leaves multi-jurisdiction
    sales tax/VAT registration, monitoring, and remittance on the operator.
  - Check platform-specific rules (e.g., Shopify/Atlassian/Steam mandate their
    own billing rails with separate rev-share tiers).
- **Local tax & entity overhead:**
  - Local profits/income tax rate, self-employment contributions, small-business
    exemptions, annual filing/audit/registered-office fees (some jurisdictions
    impose fixed annual compliance costs that crush sub-$1k/mo side projects).
- **Payout rails & FX friction:**
  - Minimum payout threshold, wire/ACH/SWIFT fees, FX conversion spread
    (often 1%–4%), holdbacks/rolling reserves, chargeback dispute fees ($15–$25+
    typical; verify live fee schedule), and supported countries/off-ramps.

## 3. Hidden infrastructure & variable cost audit

Always itemize fixed + variable monthly costs at **0 customers**, **10
customers**, and **100 customers**:

| Category | Classic hidden traps to verify |
|---|---|
| **Cloud networking** | Managed NAT gateways (~$30–$45+/mo fixed before traffic), load balancers, dedicated IPv4 addresses, cross-AZ/egress bandwidth |
| **Compute & data** | Always-on managed DB/Redis minimums, minimum container/serverless cold-start workarounds, backup/snapshot storage, log ingestion |
| **Messaging & comms** | Per-message fees (SMS, WhatsApp Business conversation templates, transactional email tiers), phone number rentals |
| **AI / LLM / media APIs** | Retry multipliers (e.g., 2.5×–5× image/video generations per accepted output), reasoning-token spikes, worst-case "power user" on flat pricing |
| **Marketplace & payment** | App store rev-share (0%–30% tiers), PSP/MoR % + fixed cents, FX spread, payout wires, affiliate/referral commissions |
| **Trust & compliance** | Domain, SSL/email DNS, business insurance (if local/B2B service), security audits/marketplace verification fees, legal templates |
| **Human time (hidden COGS)** | Chargeback responses, refund handling, password/SSO edge cases, platform API breakages/forced migrations, bookkeeping |

## 4. Killed / Skip Log schema

Keep an append-only table so dead ideas are never re-pitched unless a killing
assumption materially changes:

| Date | Idea (specific offer) | Stage killed | Verdict | Killing evidence (primary source) | Revisit only if... |
|---|---|---|---|---|---|
| `YYYY-MM-DD` | `<Buyer + JTBD + channel>` | `Stage 2` / `Stage 3` | `Skip` | `<Concrete URL / live fee / policy / funnel math>` | `<Exact condition that flips verdict>` |

Common valid kill reasons:
- Platform ToS forbids automation/resale or deprecated the required API
- Free native platform feature or incumbent covers 90% of the job
- Thin prompt wrapper fails the Anti-DIY-AI filter with zero distribution moat
- Effective hourly rate below target after realistic funnel, fees, taxes, and support
- Unbounded 7×24 SLA or mandatory live daytime calls incompatible with day job
- Fixed compliance/infra floor exceeds realistic 6-month revenue
