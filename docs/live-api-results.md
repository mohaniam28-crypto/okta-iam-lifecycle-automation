# Live API lab evidence — 2026-12-06

Source: operator-provided PowerShell outputs, Python CLI outputs, Okta System
Log events and Salesforce administration screenshots. Values that identify
users, tenants, applications and accounts are omitted. This is a personal lab,
not a production deployment or production performance SLA.

| Scenario | Result | Evidence |
|---|---|---|
| SSWS API authentication | PASS | GET current user returned ACTIVE |
| App and group discovery | PASS | Salesforce application and Sales group retrieved |
| Joiner dry run | PASS | No API write requested |
| Joiner | PASS | New STAGED user created by Python; Sales rule and group assignment observed |
| Invalid-state Mover | PASS | Rejected while user was STAGED |
| Activation | PASS | PowerShell lifecycle POST; enrollment completed; user ACTIVE |
| MFA | PASS | Email, password and FIDO WebAuthn enrollment events |
| Salesforce provisioning | PASS | PROVISIONED, SYNCHRONIZED, linked external account and successful push/sync events |
| Mover | PASS | Changed Sales to Engineering; group and app assignment removed; downstream user inactive |
| Reverse Mover | PARTIAL | Sales group and app assignment restored, but app remained STAGED/OUT_OF_SYNC when Leaver was submitted |
| Account ID continuity | INCONCLUSIVE | New app assignment external ID was empty; not proof of a duplicate |
| Leaver | PASS (Okta) | DEPROVISIONED, app assignment absent, session-clear event |
| Final Salesforce state | PASS (final state only) | Test account inactive; no independent fresh Leaver-triggered downstream event established |
| Audit collection | PASS | Sanitized lifecycle and provisioning events returned |
| Mistyped test address | OPEN cleanup | Separate unintended lab user remained active in last screenshot; deactivate in Okta and confirm Salesforce inactivity |

## Selected UTC evidence

| UTC timestamp | Event |
|---|---|
| 08:59:36.585 | user.lifecycle.create |
| 08:59:47.350 | user.lifecycle.activate |
| 09:03:04.364 | user.session.start |
| 09:09:24.822 | app.user_management.push_new_user_success; application.provision.user.sync |
| 09:11:22.615 | user.account.update_profile |
| 09:11:24.670 | application.provision.user.deactivate |
| 09:13:04.062 | user.account.update_profile (reverse) |
| 09:13:43.068 | user.lifecycle.deactivate |
| 09:13:43.101 | user.session.clear |

All listed events had outcome SUCCESS. Creation to sync was 588.237 seconds
(includes enrollment and any provisioning delay); Mover profile update to
deactivation event was 2.055 seconds. These are single observed event intervals.
The initial assignment remained STAGED until subsequent successful synchronization;
the precise trigger for recovery was not confirmed.

## Regression implemented after this run

Activation command (email enrollment still user-driven), verification gates,
Salesforce ID continuity and a sequential Mover/reverse/Leaver cycle with local
sanitized evidence. They have offline regression tests; the enhanced cycle has
not yet been run against the live tenant. Salesforce connector provisioning
is native OAuth-backed API, not a claim of SCIM. OIDC events alone do not prove
Salesforce SAML SSO; manual federation evidence is separate.
