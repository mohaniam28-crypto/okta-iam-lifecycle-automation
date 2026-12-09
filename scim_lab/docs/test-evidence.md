# SCIM integration test evidence and sign-off
**Date:** 9 December 2026 (IST) | **Tester:** Mohana Prasad
**Scope:** Isolated lab, custom SCIM 2.0 target, Okta Header Auth test application.

## Evidence provenance
The live evidence is transcribed from the tester's supplied Postman response
bodies, terminal logs, screenshots of Okta assignments/groups/import/tasks and
System Log entries. Original raw captures are deliberately not bundled because
tenant URLs, identifiers, IPs and credentials may appear. The following are
sanitized evidence excerpts, not fabricated screenshots or independent live
queries. All accounts are synthetic. Short aliases identify test records; full
UUIDs and external IDs are omitted for publication.

| Alias | Purpose | Stable SCIM ID prefix |
|---|---|---|
| Priya | Individual lifecycle and group push | 9b134b62 |
| Arjun | Rule-driven JML / rehire | c181c3be |
| Reconciliation | Existing identity match | 34b2a4ee |
| SCIM Test | Target-only identity import | 527adaa9 |
| Recovery | Outage and retry | 9543b989 |

## Summary
| Task | Outcome | Evidence labels |
|---|---|---|
| Group Push | PASS | G01–G05 |
| Group-based JML / rehire | PASS | J01–J05 |
| Import and reconciliation | PASS | I01–I03 |
| Regression and negatives | PASS | A01–A13 |
| Live recovery | PASS | R01–R05 |

### Initial user lifecycle (prerequisite)
| Case | Expected | Observed | Status |
|---|---|---|---|
| U01 | Connectivity and filter lookup | GET /Users 200 and filtered result totalResults=1 | PASS |
| U02 | Create assigned Priya | Okta POST /Users 201; assignment visible | PASS |
| U03 | Synchronize profile | GET then PUT 200; title Senior Software Engineer; enterprise department Engineering, employeeNumber EMP3001 | PASS |
| U04 | Unassign and deactivate | PATCH 200; assignment removed; System Log deprovision SUCCESS at 18:42:04 IST | PASS |
| U05 | Reassign existing target user | lookup 200, PATCH 200, GET/PUT 200; System Log reactivation SUCCESS at 18:45:27 IST; same ID, active=true | PASS |
| U06 | Invalid filter rejected | 400 invalidFilter; corrected userName eq expression 200 | PASS |
| U07 | Unauthenticated request rejected | 401; authenticated GET subsequently 200 | PASS |

U04 is corroborated by audit and request success; the separate inactive-state
JSON is explicitly shown for Arjun in J04. No claim is made that an app session
was invalidated.

### Task 1: Group Push
| ID | Action | Observed evidence | Status |
|---|---|---|---|
| G01 | Push Engineering group | filtered GET 200, POST /Groups 201, PATCH 200; Priya member | PASS |
| G02 | Remove Priya | PATCH 200, GET group 200 with members=[] | PASS |
| G03 | Add Priya back | PATCH 200; later GET shows Priya member | PASS |
| G04 | Rename to Engineering_V2 | same original group ID f4926b68 and new name | PASS |
| G05 | Delete throwaway pushed group | DELETE 204; subsequent GET on original ID 404 | PASS |

The original Engineering group was later recreated as a separate resource
(empty); Engineering_V2 was recreated and used for JML. Distinct names and
IDs, not a duplicate group-name error. Priya's user remained present; automated
A09 independently tests group deletion preserving a user.

### Task 2: Group-based JML
| ID | Action | Observed state | Status |
|---|---|---|---|
| J01 | Join Finance | Rule-managed assignment and Finance push membership; POST 201; user active=true; title Financial Analyst | PASS |
| J02 | Move to Engineering | PUT 200; same user ID; department Engineering/title Software Engineer; Finance empty, Engineering_V2 contains Priya and Arjun | PASS |
| J03 | Prepare leaver | Profile Offboarding-Lab; Engineering push membership removed; assignment initially retained | PASS |
| J04 | Remove app entitlement | PATCH 200; target user active=false; Okta group view only Everyone; profile last stored Offboarding-Lab | PASS |
| J05 | Rehire in Finance | PATCH/PUT and group PATCH 200; active=true; same SCIM ID and created timestamp; Finance contains Arjun, Engineering_V2 only Priya | PASS |

Arjun's creation at 14:18:32Z and rehire update at 14:29:55Z evidence stable
resource identity. His title remains Software Engineer on rehire; no automatic
title change was asserted. The Okta user was not globally deactivated.
The lab also included manually managed LAB_Finance / LAB_Engineering groups
for other OAuth apps; do not claim their changes were all driven by SCIM rules.

### Task 3: Import and reconciliation
| ID | Action | Observed evidence | Status |
|---|---|---|---|
| I01 | Discover target accounts | Postman created intended reconciliation user 201; Okta GET /Users?startIndex=1&count=100 200; import UI: 2 confirmed, 2 review | PASS |
| I02 | Link exact match | reconcile.scim matched existing Okta user; SCIM app individual assignment screenshot; target ID and created/modified timestamps unchanged | PASS |
| I03 | Confirm target-only new identity | scim.test no existing match; new Okta user confirmation dialog, auto-activate unchecked; final results 0 review, 4 confirmed | PASS |
| I04 | Repeat import no new unmatched accounts | Not explicitly captured; optional follow-up | NOT RUN |

### Task 4: Automated suite
The user's Windows Python 3.14.5 / pytest 9.2.0 run reported 13 passed, one
Starlette TestClient deprecation warning, 1.39s. unittest also reported 13 OK,
0.740s. The retained Phase 2 source was independently re-run with unittest
in the documentation workspace on 9 Dec 2026 (Python 3.12): 13 OK in 0.475s,
same warning. pytest was not installed in that workspace; Windows run remains
the pytest evidence. These are isolated local tests, not live Okta API calls.

| ID | Test function | Covered condition | Result |
|---|---|---|---|
| A01 | test_auth | Missing/wrong bearer -> 401 | PASS |
| A02 | test_duplicate | Case-insensitive duplicate -> 409 | PASS |
| A03 | test_filter_pagination | Match/empty/count=0 | PASS |
| A04 | test_invalid | 400 invalid input/filter; 404 missing user | PASS |
| A05 | test_lifecycle | Create/read/PUT/PATCH disable and enable | PASS |
| A06 | test_failed_patch_is_atomic | Invalid subsequent group operation does not persist prior operation | PASS |
| A07 | test_group_auth_failure_and_recovery | Auth failure then valid request | PASS |
| A08 | test_group_create_filter_and_paginate | Lookup, page count, exclusion of members, location | PASS |
| A09 | test_group_delete_preserves_user | Group deletion does not delete user | PASS |
| A10 | test_group_duplicate_and_invalid | Duplicate, bad filter, missing group and invalid members | PASS |
| A11 | test_okta_membership_patch_and_retry | Repeat add/remove and replacement | PASS |
| A12 | test_rename_pathless_and_put | Group rename and supported PUT/PATCH variants | PASS |
| A13 | test_user_jml_and_reconciliation | Simulated identity lifecycle and lookup | PASS |

### Task 5: Live provisioning outage and recovery
| ID | Test step | Observed evidence | Status |
|---|---|---|---|
| R01 | Healthy baseline | local/public health command status healthy | PASS |
| R02 | Stop origin; assign Recovery user | System Log at 20:21:38 IST: verify user exists FAILURE, Bad Gateway | PASS |
| R03 | Failure visible | Tasks shows 1 app assignment error for Recovery | PASS |
| R04 | Restart and recover | Uvicorn startup; Okta filtered GET 200; POST /Users 201; Tasks now 0 assignment errors | PASS |
| R05 | Reconcile state | GET /Users 200, totalResults=5, all 5 returned, Recovery present once active=true; original four retained with same IDs | PASS |

Sanitized sequence from supplied terminal output:
```text
GET /scim/v2/Users?filter=userName%20eq%20%22[lab-login]%22&startIndex=1&count=100  200
POST /scim/v2/Users  201 Created
GET /scim/v2/Users  200 OK
```
The Recovery creation timestamp was 14:53:32Z (20:23:32 IST). Screenshots show
the failed task before and no errors afterward. The source does not explicitly
state whether the retry was manually triggered or automatic, so this report
claims successful recovery, not a specific retry mechanism or measured SLA.
Existing users retained across restart; no claim of disaster recovery or
crash-consistent backup testing.

## AD integration checkpoint (separate, prior exercise)
Source: Okta IAM Lab & Interview Guide, 6–8 December 2026, especially sections
2–5; earlier conversation records. Not part of the SCIM automated suite.

| Area | Status | Evidence |
|---|---|---|
| AD DS/DNS installation | Verified | Windows Server 2022 DC01; domain query, services, shares |
| Directory OU and users | Verified | six department OUs/groups, Alice EMP1001 |
| Agent installation/registration | Verified | Active integration, service account and running service |
| AD user and group import | Verified in prior record | Alice confirmed and groups synchronized |
| Delegated authentication | Verified in prior record | False then True local validation; AD agent auth SUCCESS |
| AD mover/disable/enable | Verified directory actions | PowerShell and Finance token preview |
| Fully automated downstream AD JML | Partial | Not every post-import assignment/state transition captured |
| JIT account creation | Not verified | New eligible unimported user sign-in evidence absent |
| Agent HA, multi-DC, password sync | Not verified | Separate scope |

## Sign-off
The five planned advanced SCIM functional lab tasks are complete. This does not
cover all SCIM RFC features, full production security, formal OIN approval,
load/performance, failover, or every AD lifecycle path. A repeat import, fresh
signed-resource-token authorization checks and AD-driven downstream JML capture
are useful follow-on acceptance scenarios, not failures of this SCIM scope.
