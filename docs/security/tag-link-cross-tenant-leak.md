# Security advisory: Tag Link cross-customer disclosure in Frappe Helpdesk

## Summary

A logged-in Helpdesk customer can read, and modify, the identifiers and subjects
of **every other customer's tickets** through the Frappe Framework's `Tag Link`
doctype. Ticket bodies, comments and attachments stay protected; the exposure is
limited to the ticket number (`document_name`) and subject (`title`) that
Helpdesk writes into `Tag Link` when it tags each requester's first ticket.

| | |
|---|---|
| Component | Frappe Helpdesk (via Frappe Framework `Tag Link`) |
| Class | Improper authorization / information exposure (CWE-285, CWE-200) |
| Severity | CVSS v4.0 — **Medium** (vector below) |
| Fix | Available — see [Remediation](#remediation) |
| CVE | None assigned; report privately to the Frappe security team |

## Severity

| | |
|---|---|
| CVSS v4.0 vector | `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:L/VI:L/VA:N/SC:N/SI:N/SA:N` |
| Calculator | <https://www.first.org/cvss/calculator/4.0#CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:L/VI:L/VA:N/SC:N/SI:N/SA:N> |
| Band | Medium |
| CWE | CWE-285 (Improper Authorization), CWE-200 (Exposure of Sensitive Information) |

Rationale: the issue is reachable over HTTP with no mechanism to evade
(`AV:N/AC:L/AT:N`), but requires an authenticated low-privilege account — an
unauthenticated Guest is refused (`PR:L`). It discloses a limited data type
across the customer boundary (`VC:L`) and allows limited modification of the tag
rows (`VI:L`); ticket contents and service availability are unaffected.

## Root cause

`Tag Link` stores, for every tagged document, its `document_type`,
`document_name` and a human-readable `title`. In stock Frappe the doctype grants
`read`, `write` and `create` to the built-in `All` role, which every logged-in
user holds. Frappe ships a `permission_query_conditions` for `Tag Link`
([frappe#41365](https://github.com/frappe/frappe/pull/41365)) that filters only
by **doctype**, not by document: a customer who may read the `HD Ticket` doctype
can therefore list the `Tag Link` rows of *every* HD Ticket. The query condition
covers list endpoints only, so reading a single row by name and writing a row are
not restricted at all.

Helpdesk makes the leak reachable by tagging each requester's first ticket
("First Ticket"), which writes that ticket's subject into `Tag Link.title`.

## Impact

A logged-in customer can:

- enumerate the IDs and subjects of all other customers' tickets, via
  `/api/resource/Tag Link`, `frappe.client.get_list`, the report view and
  `frappe.client.get_value`;
- read any such row directly by name; and
- modify or delete those rows.

Ticket documents themselves stay protected by Helpdesk's own `HD Ticket`
permission query — direct reads return HTTP 403. The boundary that fails is the
tag metadata, not the ticket content.

## Proof of concept

A full, reproducible walk-through — a clean container, step-by-step requests, and
the exact expected output **with and without** the fix — is in
[`../testing/tag-link-permissions.md`](../testing/tag-link-permissions.md), with a
ready-to-run kit in [`../testing/tag-link/`](../testing/tag-link/). It uses only
dummy data on a disposable local instance.

Observed behaviour (clean install, one customer acting against another's row):

| Action | Without the fix | With the fix |
|---|---|---|
| List another customer's ticket subject | exposed | hidden |
| Read the row by name | HTTP 200 | HTTP 403 |
| Modify the row | HTTP 200 | HTTP 403 |
| Open the other ticket's body | HTTP 403 | HTTP 403 |

## Remediation

Scope `Tag Link` to the rows a non-privileged user owns, through two hooks in
`helpdesk/hooks.py` backed by a new module `helpdesk/extends/tag_link.py`:

- `permission_query_conditions["Tag Link"]` → `tag_link_query` — lists and reports;
- `has_permission["Tag Link"]` → `has_permission` — single-row reads and writes.

Both are required, because a query condition does not apply to a single-document
read or to a write. Desk staff (agents, managers, System Managers, Administrator)
keep full visibility, which the agent UI relies on, and tagging a ticket is
unaffected. The [testing guide](../testing/tag-link-permissions.md) shows how to
apply the fix as a self-contained delta (the new module plus the two hook lines),
so it also lands cleanly on an older pinned install, and how to verify it.

## Verification methodology and tooling

The finding was triaged, classified and validated with automated security
tooling rather than by inspection alone:

- **Static analysis** — Semgrep security rulesets (a general security-audit set,
  OWASP Top Ten, and third-party rules) swept the codebase to surface candidates.
- **False-positive verification** — a structured pass (data-flow tracing from
  source to sink, with explicit exploitability and impact gates) confirmed this is
  a true positive and bounded its impact, separating it from look-alike patterns
  that proved safe.
- **Severity classification** — the CVSS v4.0 vector above was produced with CVSS
  v4.0 scoring tooling and mapped to CWE. No CVE identifier has been assigned.
- **Dynamic reproduction** — the issue was reproduced on a disposable,
  from-scratch container, confirmed closed by the fix, and guarded by four
  automated regression tests (`helpdesk/tests/test_tag_link_permission.py`).

## Disclosure

The underlying cause is in the Frappe Framework's default `Tag Link` permissions,
which Helpdesk makes reachable across the customer boundary. Report it privately
to the Frappe security team (`security@frappe.io`) rather than through a public
issue, in line with the project's [security policy](../../SECURITY.md).
