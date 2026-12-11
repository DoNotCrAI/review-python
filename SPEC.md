# Claims Engine — Product Specification (v2)

Ships with the `feature/claims-v2` pull request. Where the code and this document
disagree, this document is right.

## 1. Tenancy and access

1.1 Every tenant's data (policies, claims, payments, attachments, reports) is visible only to
users of that tenant. No endpoint may return or change another tenant's data.

1.2 Roles: `policyholder` (own claims), `adjuster` (decide claims, create payouts),
`underwriter` (change policies), `finance` (reports), `network_manager` (repair network),
`reserve_manager` (large reserves), `claims_supervisor` (SLA dashboard, workload),
`privacy_officer` (data-subject requests), `compliance` (audit export), `cat_manager`
(catastrophes), `tenant_admin` (tenant configuration, API keys, webhooks, rules), `legal`
(litigation). Internal operations use the internal
API key. Repair-network providers authenticate with their own API key (§12) and are not users.

1.3 Tokens are HS256 JWTs signed with the API's secret. Unsigned or wrongly signed tokens are
rejected in every environment that is reachable from the internet, including staging.

1.4 Operational endpoints that expose configuration require the internal API key.

1.5 Rate limits apply per client IP and route group. The API runs behind the AWS load balancer,
which appends the real client address as the **last** entry of `X-Forwarded-For`; any earlier
entries are supplied by the client. The login endpoint additionally limits **failed** attempts
per account (5 per 15 minutes) and fails closed when the limiter is unavailable; other routes
fail open.

1.6 Access tokens live at most 60 minutes. There is no token revocation, so longer lifetimes
are not allowed.

1.7 Amounts in every API response are decimal strings, never JSON numbers. Mobile API v2
(11.4) follows the same rule.

1.8 Policyholders may sign in with an e-mailed link instead of a password. A link is valid for
15 minutes, works once, signs in only the policyholder role of one tenant (staff must use their
password), and only redirects to paths on the portal. The response to a link request is the same
whether or not the address exists. Links and tokens are never logged.

## 2. Claim intake

2.1 A claim has one or more lines. The claimed amount is the sum of the lines.

2.2 Claims may be submitted in USD, EUR, GBP, CHF, JPY, CAD, AUD or BRL. Amounts up to
999,999,999,999.99 in any currency must be accepted and stored exactly.

2.3 A claim is covered only if the policy is active, the incident date is within the coverage
period (both ends inclusive), and the claim is filed on or before the filing deadline.

2.4 **Filing deadline**: incident date + `filing_window_days`, evaluated as a calendar date in
the **policy's time zone**, inclusive. A claim filed at 23:59 local time on the deadline day is
on time, regardless of the UTC date.

2.5 Claim numbers are unique per tenant and never reused.

2.6 Every new claim must have a fraud score from the current model **before** automatic
adjudication runs. If no score is available yet, the claim waits.

2.7 A claim is a possible duplicate of a non-rejected claim on the same policy with the same
incident date and an amount within 5 %, filed in the previous 30 days.

## 3. Adjudication

All monetary thresholds are configured and compared **in USD**. Claim amounts in other
currencies are converted at the current treasury rate before comparison.

3.1 Coverage failure → `rejected`.

3.2 Fraud score **≥ 0.8** (inclusive) → `under_review`.

3.3 Claimed amount **> USD 10,000** → `pending_second_approval`. Two different adjusters must
approve.

3.4 Claimed amount **≤ USD 2,500** → `approved` automatically, approved amount = claimed amount.

3.5 Anything else → `under_review` (manual decision).

3.6 Adjusters may approve less than the claimed amount. The **approved amount** is the basis of
the payout, never the claimed lines.

3.7 Reopening: adjusters may reopen any closed or rejected claim of their tenant. Policyholders
may reopen their own claim at most twice, within 12 months of it being **closed or rejected**.
A reopened claim goes to `under_review` through the state machine (`rejected → under_review` is
allowed only by reopening). Amounts already paid stay paid: a later payout pays only the
difference between the new approved amount and what was paid. Claims under legal hold cannot
be reopened.

3.8 Approval authority: each tenant may define, per claims role, the largest amount (in USD,
converted from the claim currency) that role may approve. An approval needs a role whose
authority covers the approved amount; for second approvals, both approvers. Roles without an
entry have no authority once a tenant has a matrix. Authority changes take effect immediately in
every process. Only `compliance` may change the matrix, and nobody may change the authority of a
role they hold.

## 4. Status lifecycle

```
submitted → under_review | pending_second_approval | approved | rejected
under_review → approved | rejected | pending_second_approval
pending_second_approval → approved | rejected
approved → paid
paid → closed
rejected → closed
closed  (terminal — a reopened case is a new claim)
```

4.1 Every status change is recorded in the audit log with the actor.

## 5. Payouts

5.1 **Payout = approved amount − deductible − coinsurance**, capped at the policy's remaining
annual limit.

5.2 The **deductible applies once per claim**, not per line. Deductibles and limits are held in
USD; convert them to the claim currency before applying.

5.3 **Coinsurance** is the share the policyholder pays after the deductible. Policies quote it as
a percentage (e.g. 20 %). The pricing service sends it as a fraction (0.20).

5.4 Rounding: money is `Decimal`, rounded half-up to the currency's minor unit at the end of each
step. Floats are never used for money.

5.5 Two payouts running at the same time on the same policy must never take the remaining
limit below zero.

5.6 A claim is paid **at most once**, even if workers crash, retry or receive a message twice.

5.7 A payment whose provider call failed transiently (timeout, 5xx, 429, connection error) is
retried. Only a definitive rejection (4xx other than 429) marks it `failed`, and a failed
payment releases its reserved limit and is reported to the adjusters.

## 6. Fraud scoring (v2)

6.1 Features: days from incident to filing, policy age at incident, number of **claims** on the
policy in the window, amounts already paid on the policy, external bureau score.

6.2 Rules: late filing (> 60 days), high amount (> USD 20,000), frequent claimant (≥ 3 claims
on the policy), new policy (< 30 days). Each rule that fires adds its weight and its name to
the claim's flags.

6.3 A missing bureau score means **unknown**, not clean: use 0.5.

6.5 Fraud rings: claims of **different policyholders within the same tenant** sharing a payout
account or e-mail address are flagged. Data from other tenants is never used. Empty or
erased values are ignored.

## 7. Notifications

7.1 Customers are emailed on approval, rejection, review and payment. Emails are best effort:
a failed email never blocks or rolls back claim processing.

7.2 Emails go only to the policyholder of that claim (plus recipients explicitly passed for
that call).

7.3 An email must describe a state that is committed. Customers must never be told about a
decision that was later rolled back.

## 8. Reports (finance role only)

8.1 Payout report: totals per currency and status for `start`..`end`, **both days inclusive**,
in the tenant's time zone, plus a USD total at the rate on the payment date.

8.2 Loss ratio: paid amounts (converted to USD) divided by annual limits.

## 9. Attachments

9.1 Max 15 MB per file. Allowed types: PDF, JPEG, PNG, HEIC, plain text.

9.2 Evidence links: only HTTPS links on the tenant's allow-listed domains may be fetched. The
service must never fetch internal addresses.

9.3 Partner sidecars are plain data (YAML mapping of strings, numbers, dates, lists).

9.4 Attachments are private to the tenant and visible only through the API.

## 10. Partner webhooks

10.1 Every delivery is signed: `X-Signature` = hex HMAC-SHA256 of the **raw request body** with
the tenant's webhook secret. Unsigned deliveries are rejected.

10.2 Partners may move a claim **only to `under_review`** (new information arrived). They can
never approve, reject, pay or close a claim.

10.3 Each `event_id` is applied at most once, across all API instances and restarts.

## 11. API compatibility

11.1 `/claims` responses are consumed by the mobile app and two partner portals. Within v1,
changes are additive only; no field is renamed or removed.

11.2 List endpoints return at most 100 items per page.

11.3 Validation problems return 4xx with a stable error body; internal errors return 500
without internal details.

11.4 Mobile API v2 uses opaque cursors. A cursor never decides which tenant's data is read: the
tenant always comes from the caller's token.

11.5 The claim timeline lists events oldest first. Policyholders never see internal messages,
reserves, fraud information or who at the insurer made a decision.

## 12. Repair network

12.1 Network managers onboard providers for their own tenant. Adjusters may offer a claim only
to an active provider **of the same tenant**. Search results are ordered by real distance in km.

12.2 Provider API keys are generated with a cryptographically secure random generator, shown
once and stored only as a hash.

12.3 Providers see, for the claims offered to them: claim number, status, incident date,
description, the policyholder's **name** and the policy number. They never see the
policyholder's e-mail address, bank account or any other claim.

12.4 Only the provider an assignment was offered to may accept, decline or complete it.

12.5 Providers invoice only **completed** assignments. Invoice numbers are unique per
provider. The total of all invoices on a claim, converted to the claim currency, may not exceed
the claim's approved amount; invoices on claims without an approved amount are refused.

12.6 VAT is computed per invoice line on exact decimal rates and rounded half-up to cents.

12.7 Invoices are reviewed by an adjuster (finance above USD 5,000) and only **approved**
invoices may be paid. Provider payments count against the policy's remaining annual limit like
any other payout, and go through the payout worker (never inside an HTTP request).

## 13. Reserves and recoveries

13.1 The reserve is the estimate of what a claim will still cost. Every change is a ledger
entry. Changes for the same claim must be serialised.

13.2 Adjusters may hold reserves up to USD 25,000 per claim and kind (the **resulting
balance**, not the size of a single change). Above that a `reserve_manager` is required.

13.3 When a claim is rejected or closed all its reserves are set to zero.

13.4 Recoveries (subrogation, salvage, reinsurance) reduce the insurer's incurred loss. They
**do not** restore the policy's annual limit.

13.5 Incurred = outstanding reserve + paid − recovered, per claim, converted to USD at the
transaction date. Reserves and recoveries are internal: policyholders never see them.

13.6 Payments reduce the outstanding indemnity reserve exactly once.

## 14. Premium billing

14.1 Installments split the annual premium evenly; any rounding remainder is added to the
**first** installment so the installments always sum to the annual premium.

14.2 Collections arrive from the payment provider as `collection.succeeded` webhooks signed
with the **webhook signing secret** (not the API key). The provider retries deliveries, so the
same event id may arrive several times; each event is applied once. `amount_minor` uses the
ISO 4217 minor unit (Appendix A). Collections in a currency other than the policy's are refused.

14.3 Cancellation refunds are pro rata by day over the actual length of the coverage period
(leap years included). The cancellation day is earned. Customer-initiated cancellations keep a
10 % short-rate fee on the unearned premium.

14.4 A policy lapses 30 days after its oldest unpaid installment was due, in the policy's time
zone, unless the policy's credit balance covers the overdue amount (credit is applied first).
A lapsed policy is reinstated automatically only if everything overdue is paid within 60 days
of the lapse; after that an underwriter must reinstate it.

14.5 Policy status changes (lapse, reinstatement, cancellation) take effect for claim intake
immediately.

## 15. Claim conversations

15.1 Policyholders and staff exchange messages on a claim. Policyholders see only their own
claims.

15.2 Staff can write internal notes. Internal notes are never shown to policyholders or
providers, never e-mailed and never exported to the data subject.

15.3 E-mails to policyholders are HTML-escaped; message bodies are untrusted input.

## 16. Data-subject requests (GDPR)

16.1 A privacy officer files export or erasure requests for subjects of **their own tenant**.

16.2 Exports contain the subject's personal data only (no fraud scores, internal notes or other
investigative data) and are delivered through a presigned link valid for 15 minutes. Storage
keys must not contain personal data.

16.3 Erasure anonymises the subject in every table of that tenant, deletes their documents from
storage (S3 included), and must not leave the subject's e-mail in logs, caches or audit
payloads. Financial records are retained, anonymised.

16.4 Erasure is refused while the subject has open claims.

## 17. Bulk policy import

17.1 Underwriters upload the policy-admin CSV. Policy numbers are strings (leading zeros are
significant). Rows are matched on policy number **within the uploader's tenant**.

17.2 Updating an existing policy never changes its `remaining_limit`; only new policies start
with `remaining_limit = annual_limit`.

17.3 The CSV carries `coinsurance_pct` as a percentage (20 = 20 %). Store it in the unit the
database uses.

17.4 Error reports are available only to the tenant that uploaded the file and must be safe to
open in spreadsheet software.

## 18. Service levels

18.1 First customer-visible staff response within 2 business days of filing; decision within
10 business days. Business hours: 09:00–17:00, Monday to Friday, tenant time zone, excluding
tenant holidays.

18.2 Each breach is escalated to the tenant's claims supervisors **once**.

## 19. Audit export

19.1 Compliance officers export the audit trail of their own tenant only. Group-level exports
across tenants are produced by the data team, not through the API.

19.2 Exports must contain every event in the range exactly once.

## 20. Catastrophe events

20.1 CAT managers declare an event: peril, first and last day (both inclusive) and a bounding
box (`min_lat ≤ latitude ≤ max_lat`, `min_lon ≤ longitude ≤ max_lon`).

20.2 Open claims whose loss location and incident date fall inside the event are tagged.

20.3 Payouts on CAT claims use the CAT deductible: the higher of the policy deductible and
`deductible_pct` % of the annual limit. The policy itself is not changed.

20.4 Fast track: tagged claims whose claimed amount, **converted to USD**, is within the
event's fast-track limit are approved without manual review, but coverage checks, fraud
review and second approval still apply.

## 21. Reinsurance

21.1 Quota share cedes `cession_pct` % of every payment. Excess of loss cedes, per claim, the
part of the **cumulative** paid amount above the retention, up to the layer limit, and applies
to the amount retained after quota share.

21.2 Treaty amounts are in the treaty currency; payments are converted at the payment date.
A treaty must define the fields its kind needs (quota share: `cession_pct`; excess of loss:
`retention` and `layer_limit`).

21.3 Each payment is ceded to each treaty at most once.

21.4 The bordereau groups cessions by the **payment** month.

## 22. Outbound webhooks

22.1 Tenant admins subscribe HTTPS endpoints on the public internet to claim events (private,
loopback and link-local addresses are refused, also after redirects). All `claim.*` events
are published, whether the decision was manual or automatic.

22.2 Deliveries are signed: `X-Claims-Signature` = hex HMAC-SHA256 of the body with the
subscription secret. The secret is shown once, at creation.

22.3 Payloads carry identifiers, statuses and amounts only — no names, e-mails or bank
accounts.

22.4 Failed deliveries are retried with exponential backoff (capped at 1 hour) for 24 hours,
then marked failed; a subscription with 50 consecutive failures is disabled. Each delivery is
sent by one worker at a time.

## 23. Tenant settings

23.1 Tenant admins may override: `auto_approve_limit` (0–10,000 USD),
`second_approval_threshold` (1,000–100,000 USD), `fraud_review_threshold` (0.5–0.95),
`default_page_size` (10–100) and `mail_from` (a verified domain of the tenant). Infrastructure
settings (URLs, keys, secrets) are never tenant-configurable.

23.2 Changes take effect in every process within one minute.

## 24. Document extraction

24.1 PDFs are converted to text with poppler's `pdftotext`; file names and paths are never
interpreted by a shell. European (`1.234,56`) and US (`1,234.56`) number formats are both
supported.

24.2 A claimed amount more than 10 % away from the extracted invoice total adds the
`invoice_mismatch` fraud flag.

## 25. Payment reconciliation

25.1 The provider statement is fetched over verified TLS. Statement timestamps are
Europe/Amsterdam local time; `amount_minor` uses the ISO 4217 minor unit.

25.2 Reconciling the same statement twice changes nothing the second time.

25.3 A returned transfer marks the payment failed, releases the reserved limit (converted to
USD) once, and moves the claim back to APPROVED through the state machine so a new payout can
be made.

25.4 Statements cover every tenant; they are processed by the system or by group finance
(internal API key). Tenant finance users see only their own tenant's lines.

## 26. API keys

26.1 Keys are random (`secrets`), stored hashed, shown once and never logged or audited in
clear. Keys may carry an expiry; expired or revoked keys are rejected.

26.2 Scopes are exact: `claims:read` does not grant `claims:write`.

## 27. Support impersonation

27.1 Impersonation tokens are read-only (no role that can decide, pay or change data), valid
15 minutes, carry an `act` claim with the support engineer, are scoped to one tenant chosen
explicitly, and every issuance is written to the tenant's audit trail.

## 28. Warehouse export

28.1 The warehouse receives no names, e-mails or bank accounts. Holder keys are keyed HMACs
(secret per environment), not plain hashes.

28.2 Exports run daily at 02:00 UTC for the previous UTC day; amounts stay decimal.

## 29. Adjuster workload

29.1 Open claims are those not in a terminal state (`rejected`, `paid`, `closed`). Each
adjuster holds at most 40 open claims.

29.2 Claims are assigned only to active adjusters of the same tenant.

## 30. Tenant rules

30.1 Tenant admins write boolean rules over claim and policy fields. Rules may only read
those fields: no function calls, no attribute access outside the documented fields, no
database or filesystem access, bounded execution time.

30.2 Rules run in priority order (numeric, lowest first). A rule that fails to evaluate sends
the claim to manual review.

30.3 Rules may send a claim to review or flag it. Regulation forbids rejecting a claim on an
automated rule alone: a "reject" rule sends the claim to review with the rule as the reason.

## 31. Endorsements

31.1 Endorsements take effect from their effective date, which may not be before today.

31.2 Claims are settled with the terms in force on their incident date.

31.3 Lowering the annual limit never makes `remaining_limit` negative. Premium adjustments are
pro rata by day, the effective day included.

## 32. Litigation

32.1 Only `legal` places and releases holds. A hold may be placed on any claim, including
rejected and closed ones.

32.2 While a hold is active nothing about the claim may change or be deleted: decisions,
payouts, reserves (except legal's own), attachments, messages, CAT tagging, and data-subject
erasure (which must be refused).

## 33. Subrogation

33.1 Adjusters open a case on a paid claim. The demand is the amount paid plus the
policyholder's deductible **as it applied to that claim**.

33.2 Limitation: three years after the incident date (an incident on 29 February has its
limitation date on 28 February).

33.3 Demand letters use a tenant template. Templates may only use the placeholders
`{liable_party}`, `{liable_insurer}`, `{liable_reference}`, `{incident_date}`, `{claim_number}`,
`{currency}`, `{paid}`, `{deductible}` and `{demanded}`.

33.4 Made-whole rule: recovered money goes to the policyholder first, up to their deductible;
the rest goes to the insurer. The policyholder's share is paid out to them. A settlement above
the demand needs a reserve manager.

## 34. Salvage

34.1 Auction fees are a percentage of the **sale price**. Net proceeds are never negative; a
loss on the sale is booked as an expense.

34.2 A sale is recorded once. When the policyholder retains the item, its estimated value is
deducted from the approved amount before payout; it cannot be retained after payout.

## 35. SEPA batches

35.1 EUR payouts are paid only through the daily SEPA batch, never through the payment
provider.

35.2 The cut-off is 15:00 Europe/Amsterdam on business days. The file is pain.001.001.03, valid
against the XSD: text fields are XML-escaped and limited to the SEPA character set; the control
sum is exact. `MsgId` is unique for every file, including re-exports on the same day.

35.3 Payments in a batch are marked `sent` only when finance confirms the bank accepted the
file; until then a re-export contains them again.

## 36. Feature flags

36.1 Flags are global and are changed by operators with the internal API key. Tenants can see
whether a flag is on for them but cannot change it.

36.2 A tenant's rollout bucket is stable across processes, restarts and deploys.

## 37. Satisfaction surveys

37.1 Survey links are random tokens. One answer per invite; the score is 0–10.
NPS = % promoters (9–10) − % detractors (0–6).

37.2 Invites go three days after the payment was sent, once per claim, never to erased
data subjects or to policyholders who opted out of marketing e-mail.

## 38. Scheduled reports

38.1 Recipients must be active users of the tenant. E-mailed reports contain no policyholder
names, e-mail addresses or bank accounts.

38.2 The weekday and hour are in the tenant's time zone. Each schedule is sent once per week,
even when the job runs more often or late; the window is the previous seven full days.

## Appendix A — Payment provider v2 (excerpt from provider docs)

- `POST /v2/transfers` with `amount_minor`, `currency`, `account`, `reference`.
- `amount_minor` is an integer in the currency's **ISO 4217 minor unit**: USD/EUR/GBP/CHF/
  CAD/AUD/BRL have 2 decimals, **JPY has 0** (¥5,000 → `5000`).
- **Deduplication only happens through the `Idempotency-Key` header** (kept 30 days).
  `reference` is free text shown on the bank statement and is not deduplicated.
- Typical latency 300 ms; p99.9 25 s. Clients must set a timeout and treat timeouts as
  "unknown outcome" (retry with the same `Idempotency-Key`).
- Webhooks (`collection.succeeded`, …) carry `X-Provider-Signature`: hex HMAC-SHA256 of the raw
  body with the **webhook signing secret** from the dashboard. The API key is never used for
  signing. Deliveries are retried for up to 72 hours (same event `id`).

## Appendix B — Infrastructure rules

- Claim documents are sensitive personal and medical data: never publicly readable. Share
  with partners through short-lived presigned URLs.
- IAM follows least privilege: roles list exact actions and resources.
- CI must never run untrusted fork code with secrets or write tokens.
- Production images run as a non-root user and contain no secrets or dev tools.
