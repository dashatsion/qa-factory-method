# <Feature> coverage plan

## Scope

- Scope: <scope-name from the registry>
- Feature: <one line: where it lives in the product, main flows>
- Last verified: <YYYY-MM-DD> @ `<release commit>` (release <tag>)
- Verification: <code-verified | code-verified + UI-verified on <date> | NOT UI-verified>
- Roles: <only the roles this plan touches>

## Why this plan exists now

<2–4 sentences: what changed, and the question the plan answers.>

| | Cases |
|---|---|
| Total in suite | N |
| Automated | N |
| Manual | N |

## Requirement groups and coverage

Status: Covered / Partly covered / Needs update / Missing / Needs confirmation / Blocked by bug (KEY) / Retire.

### RG-1 · <name>

**Requirement summary:** <from the code>
**UI-verified:** <what was seen, or "not verified">

| ID | Behaviour | Priority | Status | Evidence | Autotest | Notes |
|----|-----------|----------|--------|----------|----------|-------|
| TC-A1 | <behaviour> | P1 | Covered | case `<id>` | `<spec path>` | main flow |

## Role matrix

One row per behaviour that more than one role can reach, one column per role. One case per behaviour, not per role.

| Row | Admin | Manager | Member | Case |
|---|---|---|---|---|
| TC-A1 View the invoice list | covered | = <date> | ≠ read-only → TC-A2 | `<id>` |
| TC-A3 Export invoices | covered | = <date> | ⛔ <date> | `<id>` |

`covered` the case is written for this role · `= <date>` same behaviour seen in a UI pass, no separate case ·
`≠ <how>` differs, own case · `⛔ <date>` must not see or do it, verified · `?` not walked yet.
A change that touches the feature's permissions turns `=` and `⛔` cells back to `?`.

## Write / Update / Retire

Approved by: "<the person's exact words>" on <date>

- Write: <row ids>
- Update: <row ids>
- Retire: <row ids>

## Parked

Side findings that are not this session's goal. The person chooses what runs next after step 9.

| Found | What | Status |
|---|---|---|
| <date> | <bug candidate / other feature's case / question> | waiting on <who> |

## Changelog

- <YYYY-MM-DD> <what changed in the plan and why>
