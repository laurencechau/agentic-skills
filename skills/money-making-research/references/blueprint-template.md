# 8-Pillar Operating Blueprint & decision templates

## 1. Decision comparison table (`Go` / `Conditional` / `Skip`)

| Idea | Buyer & JTBD | Anti-DIY-AI moat | Est. net $/mo (6 mo, conservative / base) | Effective $/hr (after fees, taxes, support) | Async / day-job fit | Top kill risk | Verdict |
|---|---|---|---|---|---|---|---|
| `<Offer A>` | `<who + pain>` | `<distribution / integration / SLA / IP>` | `$X / $Y` | `$A / $B` | `High / Med / Low` | `<single biggest risk>` | `Go \| Conditional \| Skip` |

## 2. Unit economics & funnel math worksheet

Show formulas explicitly — never drop unexplained revenue targets.

- **Funnel (monthly):**
  `Reach / visits (N) × click/reply rate (r1) × trial/demo rate (r2) × paid conversion (r3) = new customers (C)`
- **Steady-state paying base (at constant monthly churn `c`):**
  `Active customers ≈ C ÷ c`
- **Net contribution per customer/month:**
  `ARPU − rev-share/MoR/PSP/FX fees − variable API/infra/message cost (incl. retries) − expected refund/chargeback allowance`
- **Monthly net profit before owner time:**
  `(Active customers × net contribution) − fixed monthly infra/tools/compliance`
- **Tax reserve:**
  `max(0, Monthly net profit) × effective combined tax/withholding rate`
- **Effective hourly rate:**
  `(Monthly net profit − tax reserve) ÷ (amortized build hrs + marketing hrs + onboarding hrs + support/ops hrs + admin hrs)`

## 3. Full 8-Pillar Operating Blueprint

Complete all 8 pillars in one pass before writing product code.

### Pillar 1 — Core customer pain & ROI math
- **Target buyer (ICP):** specific role, company size, geography, tool stack.
- **Status-quo cost:** hours/week wasted, error/fine cost, or lost revenue (`$/mo`, with basis or `[UNVERIFIED]`).
- **Offer & measurable outcome:** what changes in the first 7 days.
- **Anti-DIY-AI proof:** why prompting a frontier LLM directly does not replace this offer.
- **Payback ratio:** customer monthly ROI ÷ price (aim for clear, defensible multiple on B2B offers).

### Pillar 2 — Promotion & distribution funnel
- **Primary channel (async/low-friction preferred):** e.g., marketplace SEO, high-intent forum/community answers, programmatic free micro-tools, targeted cold email, partner referrals.
- **Secondary channel:** backup if primary underperforms or platform restricts reach.
- **Weekly repeatable cadence:** exact hours/week and concrete action count (e.g., 10 tailored async teardowns/week, 1 SEO comparison page/week).
- **Expected funnel numbers:** conservative & base conversion rates + time to first 5 paying customers.
- **Introvert / schedule check:** no mandatory cold calling or daytime meetings unless explicitly acceptable.

### Pillar 3 — Trust & risk-reversal mechanics
- **Zero-friction proof:** no-signup interactive demo, sample report, or read-only audit before asking for payment or OAuth scopes.
- **Risk reversal:** free trial, outcome guarantee (bounded to prevent abuse), or cancel-anytime monthly terms.
- **Zero data lock-in:** documented CSV/JSON export, clean uninstall/data-deletion guarantee.
- **Credibility signals:** verifiable case study, live status/changelog, clear operator identity, security/compliance summary page.

### Pillar 4 — Pricing, payment & tax flow
- **Pricing tiers & anchor:** exact tiers, billing interval (monthly/annual/usage cap), protection against unbounded power-user API cost.
- **Billing rail:** Marketplace billing vs MoR vs direct PSP — cite verified live fee schedule (or `[UNVERIFIED]`).
- **Cross-border tax & withholding flow:** buyer location → billing entity → withholding check (e.g., 0% active software/MoR vs 30% non-treaty royalty exposure) → payout rail → FX spread → local tax reserve.
- **Unit margin table:** gross price, fees, variable cost (with retry buffer), tax reserve, net take-home per customer.

### Pillar 5 — After-sales, SLA boundaries & retention
- **Support channel & hours:** async email/ticket only; explicit response window (e.g., within 24–48 business hours, evenings/weekends compatible).
- **What is excluded:** no 7×24 pager, no custom unpaid feature work, no live screen-share calls on base tier.
- **Self-serve deflection:** searchable FAQ, status page, diagnostic logs, automated retry/alert emails.
- **Retention loops:** monthly ROI digest email, renewal reminders, usage/anomaly alerts that re-prove value without manual chasing.

### Pillar 6 — Security, privacy & regulatory compliance
- **Minimal data footprint:** least-privilege OAuth scopes, avoid storing PII/credentials/payment cards whenever avoidable.
- **Technical baseline:** TLS, encryption at rest, isolated tenant scoping, secret manager, webhook HMAC verification, audit logs.
- **Privacy & legal:** Terms of Service, Privacy Policy, DPA (if B2B/EU), data retention & deletion timeline, platform ToS compliance.
- **AI/content guardrails:** hallucination disclosure, human-in-the-loop before irreversible actions, clear disclaimer if touching regulated areas.

### Pillar 7 — Client self-setup / turnkey onboarding
- **Time-to-value target:** 5–15 minutes, zero sales/onboarding call required.
- **Step-by-step customer flow:** exact clicks/inputs from signup → connected → first visible win.
- **Pre-built defaults:** starter templates, sample dataset, dry-run/preview mode before live mutation.
- **Failure recovery:** actionable error messages, automated health check, clean disconnect/rollback instructions.

### Pillar 8 — Cheap kill gates & Week-0 / Week-1 validation test
- **Cap before code:** max cash spend (`$X`) and max hours (`Y hrs`) over 7–14 days.
- **Validation asset:** clickable mock/Loom, landing page + waitlist/pre-order, concierge manual delivery for 3–5 buyers, or direct async outreach with sample output.
- **Quantitative pass/kill thresholds:**
  - **PASS (`Go`):** e.g., `>= X` qualified replies / demo completions and `>= Y` paid pre-orders/LOIs/pilot invoices at target price.
  - **PIVOT (`Conditional`):** interest present but price/channel/scope mismatched — state the single adjustment to re-test once.
  - **KILL (`Skip`):** below threshold after full test sample — log in Killed / Skip Log and move on cleanly.
- **Build-only-after-gate rule:** list the exact MVP scope unlocked *only* if the Week-0/Week-1 test passes.
