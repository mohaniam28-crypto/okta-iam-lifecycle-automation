# Live API lab evidence — 2026-12-06

## Initial run (before permanent remediation)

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
sanitized evidence. They were initially validated offline; the subsequent live run is documented below. Salesforce connector provisioning
is native OAuth-backed API, not a claim of SCIM. OIDC events alone do not prove
Salesforce SAML SSO; manual federation evidence is separate.

## Successful automated regression after permanent remediation

Operator-provided CLI output dated 2026-12-06 16:07:58 UTC (21:37:58 IST).
The earlier failed reverse Mover and failed Sales baseline remained valid negative
results: the app was STAGED / OUT_OF_SYNC, unlinked, and the Salesforce user inactive.
Okta Tasks explicitly reported a blank profile. Read-only API checks confirmed that
the group assignment and app-user profile were blank. Salesforce SOQL independently
resolved Standard User to a valid profile ID, and the Okta app schema confirmed
that the base attribute `profile` references Salesforce `ProfileId`.

The operator saved Standard User in the Salesforce app group's Profile URL dropdown;
the group and user assignment APIs subsequently returned Standard User. An existing
staged assignment did not synchronize immediately; subsequent verification passed.
The exact retry/recovery action was not captured. The next full cycle did not require
manual intervention between stages.

| Stage | Result | Okta | Salesforce | Verification seconds |
|---|---|---|---|---:|
| Sales baseline | PASS (9/9) | ACTIVE, GROUP, synchronized | Active, Standard User, linked | 3.322 |
| Mover | PASS (10/10) | ACTIVE, Engineering, unassigned | Inactive, same ID | 3.108 |
| Reverse Mover | PASS (10/10) | ACTIVE, Sales, GROUP, synchronized | Reactivated, same ID | 2.940 |
| Leaver | PASS (10/10) | DEPROVISIONED, unassigned | Inactive, same ID | 3.085 |

All 39 reported checks passed (some checks are conditional/not applicable to non-Sales
states). The four verification durations total 12.455 seconds, not total cycle runtime
or a production SLA. Salesforce retained its record and profile during deactivation;
the Engineering user's inactive Salesforce record still showed Sales, as expected
from the reported state. Leaver retained Sales group membership in Okta but had no app
assignment and the downstream account was inactive. This is not evidence of removal
from every group or revocation of every existing session.

### Selected successful audit events (UTC)

| Timestamp | Event |
|---|---|
| 16:07:41.993 | user.account.update_profile |
| 16:07:42.036 | group.user_membership.remove |
| 16:07:42.089 | application.user_membership.remove |
| 16:07:44.458 | application.provision.user.deactivate |
| 16:07:44.475 | application.provision.user.deprovision |
| 16:07:47.245 | user.account.update_profile |
| 16:07:47.287 | group.user_membership.add |
| 16:07:48.123 | application.provision.user.reactivate |
| 16:07:49.796 | application.provision.user.push_profile |
| 16:07:54.270 | application.provision.user.deactivate |

Every listed outcome was SUCCESS. Reported audit events are a bounded snapshot;
other events may arrive later. The cycle began with an existing active identity,
not a newly created Joiner; initial Joiner evidence is separate above.

### Preventive automation (V3, offline-tested)

Read-only preflight compares the persistent app-group profile with the configured
expected value before the cycle performs lifecycle writes. Blank, missing and
unexpected profiles block execution. Salesforce API version normalization accepts
both the CLI and REST formats; the Python-specific environment variable prevents
a shared-shell conflict. The new V3 guard has offline tests; it was not part of
the live V2 regression recorded above.
