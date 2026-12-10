# Authorization test evidence — 10 December 2026

## Outcome
- Windows automated test run: 32 passed, 15 subtests passed, 1 nonblocking Starlette TestClient deprecation warning, 1.77 seconds.
- Development environment: 32 automated tests reported passed during package preparation.
- Live authorization: 11 of 12 planned scenarios passed (9 directly supported by screenshots; 2 operator-confirmed). One independent department-only ABAC scenario remains automated-only.
- AD group cleanup: directly verified on the Windows Server VM. Post-cleanup import and AD-based downstream entitlement verification remain to be confirmed.
- Publication/security scanning of this module: pending at time of report.
- Prior SCIM module: 13 automated tests passed independently; not part of the 32 authorization tests.

## Environment
Windows Server 2022 domain controller, Okta AD Agent, Okta custom authorization server, Web OIDC client, Postman, FastAPI on localhost:8002, Python 3.14.5 and pytest 9.2.0 on Windows. Lab user and tenant identifiers are omitted from this report; the employee identifier remained unchanged throughout.

## Live scenarios
| ID | Action / condition | Expected | Actual | Evidence |
|---|---|---|---|---|
| JWT-01 | Real access token, GET /api/profile | 200 | 200; Finance profile | Screenshot, 1.14 s |
| RBAC-01 | Finance group and finance.read, GET /api/finance | 200 | 200 Finance access granted | Screenshot, 5 ms |
| ABAC-01 | Finance group, scope, Finance department and senior title | 200 | 200 Sensitive finance access granted | Screenshot, 5 ms |
| JWT-02 | No Auth for profile | 401 | 401 Access token required | Screenshot, 6 ms |
| JWT-03 | Invalid bearer credential | 401 | 401 Invalid or expired access token | Screenshot, 8 ms |
| JWT-04 | ID token submitted to API | 401 | 401 Invalid or expired access token | Screenshot, 1.27 s |
| SCOPE-01 | Valid token with Finance group but no finance.read | 403 | 403 Insufficient scope; profile check 200 | Screenshots, 4 ms denial |
| RBAC-02 | Finance user accessing Engineering | 403 | Operator confirmed expected results after correcting route capitalization and regenerating token | Operator confirmation |
| ABAC-02 | Finance group and scope but Junior Financial Analyst title | 403 | Operator confirmed expected ABAC denial after obtaining fresh token | Operator confirmation; AD/Okta title evidence |
| ABAC-03 | Finance group and scope with senior title but non-Finance department | 403 | Automated test passed; isolated live test not run | pytest wrong-department test |
| JML-01 | Moved employee uses fresh Engineering token against Finance | 403 | 403 Required group membership missing | Screenshot, 4 ms |
| JML-02 | Same user accesses Engineering | 200 | 200 Engineering access granted | Screenshot, 983 ms |

Additional live checks: after the mover, profile returned 200 and contained only the Engineering lab group, Engineering department, Software Engineer title, engineering.read scope, and the unchanged employee identifier. Sensitive Finance also returned 403 (missing group). These are supporting checks, not extra rows in the 12-scenario denominator. Response times are single observations, not performance statistics.

## AD and hybrid identity evidence
1. DNS, KDC, Netlogon, NTDS and Okta AD Agent all running. The agent updater was stopped; the agent itself was healthy.
2. AD user began in Finance, Senior Financial Analyst, enabled.
3. AD title changed to Junior Financial Analyst; Okta profile screenshot confirmed the imported title.
4. A previously issued token still displayed the senior title and lacked finance.read. Its denial was due to missing scope, not ABAC. A new token was generated; operator confirmed the expected title-only ABAC result.
5. AD department and title updated to Engineering / Software Engineer. Fresh OAuth token produced Engineering-only lab group, Engineering scope and correct updated claims.
6. AD group inspection revealed stale GG-Finance despite the successful Okta API transition. Operator removed GG-Finance and added GG-Engineering. Final AD output showed Domain Users and GG-Engineering only.
7. Pending: confirm import after group cleanup and check any AD-group-based application entitlements.

## Troubleshooting records
| Symptom | Diagnosis / resolution | Evidence |
|---|---|---|
| OAuth authorization 400 | Callback URI not registered; registered exact Postman callback | Subsequent token issuance successful |
| API 401 with issued token | Verified token claims and aligned client allowlist; fresh token plus server configuration yielded 200 | Exact initial cause not independently isolated |
| GET /api/Engineering returned 404 | URL path was case-sensitive; corrected to /api/engineering | Operator confirmed group denial afterwards |
| Sensitive API unexpectedly returned insufficient scope | Old token lacked finance.read and retained former title; new token requested with correct scope | Operator confirmed expected ABAC test |
| AD membership still Finance | Department update did not alter independent AD security-group membership | Direct command output confirms cleanup |

## Automated coverage
32 test methods and 15 successful subtests include valid/invalid signature, wrong issuer/audience/client, expired/future token times, unknown signing key, missing claims, malformed claim types, ID token rejection, missing credentials, JWKS connectivity failure, invalid configuration, Finance/Engineering access, missing/wrong group, missing scope, missing/wrong ABAC attributes, health and fresh-token mover behavior. Tests use signed local JWTs and mock remote JWKS retrieval; they do not prove real provider integration, which is separately evidenced above.

## Evidence provenance and disclosures
This report draws on supplied terminal transcripts, Postman/Okta screenshots and operator confirmations. Raw JWTs, secrets, screenshots containing tokens and real tenant identifiers are intentionally excluded. An access token was exposed in the conversation; revocation was advised, but successful revocation has not been evidenced. No claim of immediate old-token revocation, live independent department-only denial, downstream AD access removal, or successful GitHub publication is made.
