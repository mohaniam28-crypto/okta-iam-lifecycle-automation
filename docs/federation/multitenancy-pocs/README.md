# Multi-tenant identity federation, lifecycle and API isolation — Okta lab
 
**Lab execution:** 19–21 December 2026 · **Report date:** 21 December 2026

A personal enterprise-style IAM proof of concept: central Okta brokers inbound identities, AD remains the employee identity lifecycle source, and tenant-specific application assignments and signed JWT claims enforce resource access. Built and exercised in a non-production lab. This is not a claim of production deployment or compliance certification.

**Companion:** [Executable scenario and negative-test matrix](test-matrix.csv) (filterable spreadsheet/CSV). Each row records setup/action, expected behavior, observed evidence, status and provenance. It is a test specification and execution record, not an automated test runner.

## 1. Executive summary

| POC | Scenario | State at close of session |
|---|---|---|
| 01 | Multi-IdP federation with JIT | Previously completed, user-confirmed; subsequent federation and inventory observations corroborate provider setup |
| 02 | Same-email account collision prevention | Previously completed, user-confirmed; distinct tenant-qualified central accounts verified |
| 03 | Cross-tenant application isolation | Core scenarios validated; 8/8 live assignment checks passed, application denial observed; reverse interactive denial user-confirmed |
| 04 | REST-backed pre-provisioning with JIT disabled | Core security behavior validated using an existing staged user; brand-new REST creation explicitly blocked by free-org email restriction |
| 05 | AD-authoritative lifecycle and external authentication | Core lifecycle and federation recovery validated; group reconciliation anomaly and pre-expiry token invalidation remain open |
| 06 | Automatic IdP discovery and routing | Core patterns validated: Keycloak, Entra SAML/OIDC, precedence, native Okta; full route-specific negative and availability coverage partial |
| 07 | Product-specific Okta Federation Broker Mode | Not implemented or entitlement verified. General inbound identity brokering was implemented; those are not interchangeable claims |
| 08 | Tenant-specific JWT claims and API authorization | Core live HTTP access matrix and signed-token validation passed |
| 09 | JML automation and Python/Pytest validation | Partial: prior lifecycle automation and current targeted REST/unit tests, not a one-command end-to-end nine-POC regression |

Seven of nine POCs have their **core functional goals demonstrated or previously reported complete**, but this does not mean every acceptance criterion passed. POC 04's fresh-user REST creation and POC 05/06 edge cases remain qualified. POC 07 is pending and POC 09 is partial. Review the matrix rather than reporting a blanket pass rate.

### Scope and evidence discipline

- `PASS`: an observed matching result in user-supplied console/Postman/System Log evidence, or a clearly identified offline test. No independent live Okta execution was performed while writing this report.
- `REPORTED_PASS`: previously completed or user-confirmed observation without a complete independent trace in this record.
- `REUSED_PASS`: reuse of evidence from an already tested POC. Not another independent execution.
- `PARTIAL`: some evidence, but a required assertion or end-to-end trace is missing.
- `BLOCKED`: attempted but prevented by environment/entitlement/policy.
- `NOT_RUN`: planned test only; not a failure or pass.
- `OPEN_ISSUE`: observed unresolved anomaly.
- `OFFLINE_PASS`: local synthetic automated test reported passed; not a live tenant test.

The matrix contains **88 scenario rows: 45 positive and 43 negative**, across all nine POCs. Status distribution: 37 PASS, 7 REPORTED_PASS, 5 REUSED_PASS, 15 OFFLINE_PASS, 8 PARTIAL, 1 BLOCKED, 1 OPEN_ISSUE and 14 NOT_RUN. Several rows aggregate or reference earlier evidence: these counts are documentation coverage, not 88 independent executions.

The report deliberately omits original admin/user personal identities, org URLs, tenant IDs, issuer hostnames, client IDs, external UUIDs, token material, passwords, cookies, raw inventory/report JSON, and screenshots. All identifiers below are lab labels or examples. Keep private evidence on the lab workstation. No files with live values belong in Git.

## 2. Architecture and design boundaries

```mermaid
flowchart LR
    AD["Windows AD — source of truth"] -->|"AD Agent import / lifecycle"| HUB["Central Okta / Universal Directory"]
    A["Tenant A — Entra ID"] -->|"SAML or OIDC"| HUB
    B["Tenant B — Keycloak"] -->|"OIDC upstream"| HUB
    C["Tenant C — partner Okta"] -. "Planned, not configured" .-> HUB
    HUB --> ROUTE["Discovery rules + explicit account links"]
    ROUTE --> POLICY["Central MFA + application policy"]
    POLICY --> WEB["Web client — Tenant A + approved internal groups"]
    POLICY --> SPA["SPA client — Tenant B + approved internal groups"]
    WEB --> AS["Central custom authorization server"]
    SPA --> AS
    AS -->|"Signed access token: aud, cid, scp, tenant_groups"| API["Python resource server / tenant A or B"]
    HUB --> LOG["System Log + REST inventory"]
    API --> RESULT["HTTP 200 / 401 / 403 evidence"]
```

| Layer | Role in this lab | Boundary |
|---|---|---|
| AD | Employee identity profile, account lifecycle and imported AD groups | External authentication is not a replacement for lifecycle sourcing |
| Entra / Keycloak | Upstream credential authentication | No automatic external profile sourcing for the tested AD-linked Keycloak IdP |
| Central Okta | Identity correlation, JIT or explicit linking, IdP selection, MFA, app assignment and token issuance | Central Okta remains the relying party for upstream identity and issuer to downstream clients |
| Authorization server | Custom AS, API audience, scope, tenant entitlement claims | An upstream token or ID token is not the resource API credential |
| Python resource API | Verify token authenticity and tenant permission independently of app launch | Synthetic group-based isolation, not a tenant database or production gateway |
| Monitoring | Okta System Log, AD/Keycloak logs, REST readback, Postman, unit tests | Preserve correlation and timestamps locally; don't export credentials |

### Environment and ports

| Component | Lab arrangement |
|---|---|
| Workstation | Dell G7, WSL2 Ubuntu 24.04; Python 3.12 virtualenv |
| AD | Windows Server lab; AD Agent operating service confirmed running; update service observed stopped |
| Keycloak | Existing Docker deployment, tenant-b realm, HTTP loopback 8080 |
| Nginx federation proxy | Docker, host loopback 18080 to proxy 8080 |
| HTTPS ingress | Temporary Cloudflare Quick Tunnel on Windows, directed to proxy 18080, not raw Keycloak/admin |
| Local resource API | Loopback 127.0.0.1:18081; never tunneled |
| n8n | Existing deployment at 5678; not modified or used for these federation tests |

The initial successful read-only inventory returned 3 IdPs, 19 apps, 24 groups, 4 group rules, 12 returned user records (10 active, 2 staged), one custom AS, 24 original claims and 13 original scopes; no inventory API errors. Later tenant scope/claim changes occurred separately. The ten-active-user practical constraint and free-org email restriction affected the actual test path.

### Tenant and application design

| Identity cohort | Central group | Assigned downstream client |
|---|---|---|
| A via Entra | TENANT_A_ENTRA_USERS | Web |
| B via Keycloak | TENANT_B_KEYCLOAK_USERS | SPA |
| C partner Okta | TENANT_C_OKTA_USERS | Reserved; no external partner Okta configured |
| Internal AD | LAB_Engineering / other approved internal groups | Existing authorized apps, both Web and SPA where already assigned |

Existing finance and engineering app assignments were preserved. Exact names of existing OIDC apps: `IAM_Workflows_OAuth_Web` and `IAM_Workflows_OAuth_SPA*` (the displayed SPA label included a suffix). Membership of an app and authorization to API data are separate controls.

## 3. POC implementation and validation

### 01 — Multiple external IdPs with JIT
 
- **Requirement:** allow partner identities to authenticate upstream and establish central accounts when JIT is intentionally enabled.
- **Configuration:** configured three inbound IdPs: Customer_A_Entra_ID (OIDC), LAB_Entra_SAML_IdP (SAML), Customer_B_Keycloak_ID (OIDC). The Keycloak IdP was initially observed with provisioning AUTO and assignment to the tenant-B group. The external Okta provider was not configured.
- **Flow:** start at central application → select or route to upstream IdP → authenticate → central Okta correlates/provisions identity as policy permits → central app authentication/MFA → app/token access.
- **Evidence:** prior user confirmation of completed JIT federation; later both Entra protocols and Keycloak login/token results independently supported the configured federation. These later logins do not themselves prove fresh JIT creation.
- **Negative design:** unsupported issuer, signature, invalid callback, unmapped/unknown identity, unassigned app. See matrix; tests not actually performed are marked NOT_RUN.

### 02 — Same-email collision prevention

- **Requirement:** different users in different upstream tenants can share an email without becoming the same Okta identity or inheriting access.
- **Implementation:** tenant-qualified central login mapping, e.g. Keycloak `idpuser.email + ".tenant-b.example.test"`; a separate tenant-A namespace. Preserve the original email as an attribute where permitted. Disable broad automatic account linking; explicitly correlate an authorized central user to the verified upstream subject.
- **Evidence:** distinct central record IDs and separate group membership for the similarly named A/B identities; both tenant claims tested independently. Earlier collision scenario was user-confirmed complete.
- **Boundary:** namespace separation by itself is not identity proof. Use provider identity plus stable subject correlation, verified ownership, and collision checks. Attempted malicious link takeover is not claimed as tested.

### 03 — Cross-tenant application access isolation

- **Requirement:** Tenant A must not launch B's app and vice versa.
- **Configuration:** assign Web to tenant A group, SPA to tenant B group; preserve unrelated internal finance/engineering assignments. Avoid assigning all tenant users to both.
- **Read-only verification:** enumerate members by group and actual assigned users per app. Four existing test users (two A, two B) × two apps = **8/8 PASS** against expected membership.
- **Interactive verification:** A Web token issuance; A SPA denied with `user_not_assigned` shown in System Log. B SPA success; reverse B Web denial user-confirmed with a client failure log, although its actor-level correlation was not retained in the supplied text.
- **Coverage reuse:** POC 06 TC08/TC10 cross-tenant denial references this existing test. No repeat required solely to increase test count. Application-specific routing selection is a distinct assertion.

### 04 — REST-backed provisioning, JIT disabled

- **Requirement:** upstream-only user must not cause creation of a central user when JIT is disabled; authorized, explicitly linked existing user can authenticate.
- **Initial IdP policy:** provisioning action AUTO; account linking DISABLED; profileMaster false. Set provisioning action DISABLED and retain disabled automatic account linking. Confirm through GET on the IdP.
- **Negative:** test a dedicated upstream identity whose computed central login does not exist. User-reported denial (creation disabled) and mapped login lookup 404. Verify no unauthorized account creation.
- **Capacity issue:** ten active user records. One dedicated prior SCIM recovery test user was deliberately deactivated following dependency review, with 200 and DEPROVISIONED; nine active then observed. Downstream SCIM deprovision result was **not verified**. No admin account removed, no users deleted.
- **Fresh-create attempt:** POST user with federation provider resulted in HTTP 400 / E0000001: free org required email domain matching org creator. This is a **blocked** test, not successful fresh provisioning. Do not bypass the restriction with invented corporate email addresses.
- **Validated alternative:** reused an existing staged identity without dashboard app links; REST-updated the central login (HTTP 200, retained existing email), removed unrelated Engineering group (204), assigned Tenant B group (204), activated (200, PROVISIONED), verified exact explicit upstream subject link (200). Subsequent login/token success changed status to ACTIVE, credential provider SOCIAL. Local resource B returned 200; A returned 403.
- **MFA:** user reported a passkey challenge at central Okta after upstream authentication; avoid claiming exact authenticator protocol without matching log details.
- **Outcome:** manual/REST pre-provisioning and linking of an existing record with JIT disabled demonstrated. Brand-new account creation is pending on a suitable authorized tenant.

REST interfaces used or checked:

| Operation | Method and path (placeholders) |
|---|---|
| Discover IdP | GET /api/v1/idps/{idpId} |
| Lookup user | GET /api/v1/users/{userIdOrLogin} |
| Attempt fresh creation | POST /api/v1/users?activate=true&provider=true |
| Partial update existing user | POST /api/v1/users/{userId} |
| Modify Okta-managed lab group | PUT or DELETE /api/v1/groups/{groupId}/users/{userId} |
| Activate approved synthetic account | POST /api/v1/users/{userId}/lifecycle/activate |
| Verify existing association | GET /api/v1/idps/{idpId}/users/{userId} |
| Link verified upstream subject | POST /api/v1/idps/{idpId}/users/{userId} |

These are documentation of lab operations, not instructions to run writes blindly. Before linking, read the existing association, independently confirm the exact upstream subject for that issuer/client, preserve original state, and stop if there is a conflicting link.

### 05 — AD-authoritative identity with external IdP authentication

**Requirement:** AD-owned employee profile and lifecycle remain authoritative when the employee authenticates against Keycloak; central policy controls access despite valid upstream credentials.

1. Baseline AD test employee enabled; AD Agent running. Central status ACTIVE, provider ACTIVE_DIRECTORY, directory assignment SYNCHRONIZED, department Engineering and employee-number profile populated; imported GG-Engineering and approved LAB groups present.
2. Link the same existing central user to a dedicated Keycloak upstream subject. GET initially 404, link POST 200, readback 200. JIT, automatic linking and external profile sourcing disabled. Central credential provider still ACTIVE_DIRECTORY.
3. Fresh external authentication succeeded: Keycloak credential challenge, user-reported central passkey; System Log showed social login success, Okta Verify MFA and token grant. Verify signed token using central issuer/JWKS, expected user/client, department, employee number, LAB_Engineering, and absence of tenant A/B privilege. Existing LAB group assignment was not proved dynamically derived from AD.
4. Save private readback baseline (account, groups, applications, link, factors). Disable only the dedicated AD user with `Disable-ADAccount` and confirm Enabled=False. Immediately central user was still ACTIVE, demonstrating a sync window.
5. Manual AD import completed. System Log showed import-triggered user deletion, session clearance, logout and imported group membership removal. Central user DEPROVISIONED; directory/Web/SPA assignments returned 404; external link returned 404; local Okta groups remained. Factors lookup 404 is not proof factors were deleted.
6. Attempt fresh upstream federation after central deprovisioning; user-reported creation-disabled denial. With JIT disabled, unknown/unlinked upstream identity did not automatically recreate this account.
7. Check old access token: signature valid, expired at the time of test; online introspection returned active=false. **This does not demonstrate immediate pre-expiry revocation.** Record as partial; no claim of instant offline JWT revocation.
8. Enable the original AD user and reimport. Same central ID ACTIVE, AD provider restored, directory assignment synchronized, Web/SPA assignments ACTIVE. External IdP link did not restore automatically (404); explicitly restore approved same external subject (200), then verify.
9. Generate new token and verify cryptographically. Final user ID, username, SPA client, Engineering department, employee number, Engineering group and tenant A/B privilege separation passed. Authenticator factor signed_nonce appeared ACTIVE in restoration readback.

**Open reconciliation finding:** after restoration, Okta's AD-imported GG-Finance group unexpectedly contained the lab employee despite AD showing only GG-Engineering and no GG-Finance members. The group referenced the directory integration, and no direct application assignment for GG-Finance was returned. Cause not established; do not claim complete entitlement restoration or fabricate root cause. Reconcile via supported AD import troubleshooting, source object ID, import rule/scope, membership and resulting app/token entitlement checks. Do not directly manipulate an AD-sourced group from Okta to hide discrepancy.

**Observed lifecycle:** AD owns enable/disable → import synchronizes central status → account/app/link state transitions → subsequent sign-in is denied or restored according to central policy. This was not a zero-latency guarantee; measured import delay matters. Earlier AD Agent outage/FastPass behavior was a separate experiment, not equivalent to an AD account-disabled test.

### 06 — Automatic discovery and routing
 
**Requirement:** route an entered identity automatically, without forcing an IdP parameter in the authorization URL. First-match rule order, app criteria and fallback must remain intentional.

| Ordered rule | Criteria / outcome during lab |
|---|---|
| LAB_Entra_SAML_Routing | Exact test Entra login; Entra SAML, higher priority than domain rule |
| Customer_A_Entra_Routing | Entra domain suffix; Entra OIDC |
| Internal_AD_Routing | Internal AD domain suffix; native Okta |
| Customer_B_Keycloak_Routing | Tenant-B central-login suffix/regex, scoped to SPA; Keycloak OIDC |
| Default Rule | Native Okta fallback |

The first three and default existed at inventory. A narrow Keycloak rule was added; original SAML rule temporarily disabled to demonstrate fallback to the Entra OIDC rule. Its reactivation was reported; confirm current ordering/status locally before reusing. Do not globally alter rule ordering on an existing tenant without capturing baseline.

**Observed flows:**

- Tenant B: clear cookies, enter tenant-qualified central username, redirected to Keycloak, enter upstream username/password, then central Okta challenge and token grant. Token signature, expected B subject, SPA client, tenant-B group, absent A group and `tenant.read` passed.
- Entra SAML: exact test user routed to Entra. System Log: Authenticate user via IDP SUCCESS (SAML), Okta Verify MFA, Web access-token grant. A membership verified and B excluded.
- Entra OIDC: temporarily deactivate exact SAML rule; same username matches domain rule; System Log social login SUCCESS followed by MFA and Web token grant. Restores prior rule state after experiment.
- Internal: native Okta authentication with Okta Verify observed. This does not separately prove AD password delegated authentication in this particular test.
- Default: unmatched native Okta administrator signed into Dashboard/Admin Console, including step-up. No direct rule-ID trace established; avoid changing admin access solely to force an OAuth test.
- Cross-tenant app denial: already covered by POC03. Entra→SPA `user_not_assigned` explicit; B→Web denial reported. This proves access denial, not independently the negative *routing rule evaluation* for the wrong app.
- Provider failure: temporary tunnel DNS failures and failed token-generation/blank page observed. Recovery successful; controlled failover and no-token assertion with correlated event sequence remain untested.

Routing-specific original TC08 (app condition) is **partial**, TC10 (cross-tenant app denial) reuses POC03, same-email two-route test and controlled provider failure remain partial. Do not confuse POC number 08 (JWT) with POC06 testcase TC08.

### 07 — Okta Federation Broker Mode (product-specific)

The central Okta design implements ordinary inbound SAML/OIDC brokering and authorization. The named product-specific Federation Broker Mode was neither enabled nor verified. Confirm tenant feature availability and documented semantics before planning any configuration. Partner Okta as an upstream IdP is also still planned and should not be represented as an executed fourth provider. Separate tenant entitlements and safe test identities are prerequisites. Matrix includes planned positive and negative acceptance cases only.

### 08 — Tenant JWT authorization

**Requirement:** even if a user holds a legitimate Okta access token, it must not grant another tenant's data.

- Use existing custom AS (`/oauth2/default` in lab), API audience `api://default`, scope `tenant.read`, new resource claim `tenant_groups`. Claim filter `^TENANT_.*_USERS$`; preserve existing `groups` claim filter `^LAB_.*$`.
- Existing Web / SPA clients have application-assignment gate plus separate AS policy/rules. Added tenant-specific authorization-code rules and requested `openid profile email tenant.read`; scope limited to approved groups. Review whether a temporary misplaced tenant-B Web rule still exists; its removal was not independently verified.
- Auth Code + PKCE was used with Postman for the user flow, not client credentials. SPA client auth method `none` verified; empty secret for that public client. Web client settings must match the actual configured token authentication method; do not assume a secret is needed or disable auth to make a test pass.
- JWT validator fetches trusted AS public JWKS, verifies RS256 signature, issuer, audience, expiry and required claims; checks allowlisted `cid`, list-typed `scp`, required scope and tenant group. Resource API listens on loopback only.

| Authenticated caller | GET /tenants/a | GET /tenants/b |
|---|---:|---:|
| Tenant A | 200 | 403 |
| Tenant B | 403 | 200 |
| No bearer token | 401 | 401 |

Real user-supplied token/API observations and assignment results are distinct from offline synthetic tests. A valid but unauthorized token should produce 403; missing, expired, malformed, untrusted or wrongly bound tokens are rejected with 401 by the lab API as applicable. Actual code treats malformed groups as insufficient privilege (403). The API validates bearer JWTs locally and does not provide real-time user/entitlement revocation or object-level datastore enforcement. Do not expose it as a production service.

**Example lab configuration (placeholders only):**

```bash
cd ~/projects/okta-rapid-poc
source .venv/bin/activate
export OKTA_ISSUER='https://YOUR-OKTA-ORG.okta.com/oauth2/default'
export API_AUDIENCE='api://default'
export OIDC_CLIENT_ID='YOUR_WEB_CLIENT_ID,YOUR_SPA_CLIENT_ID'
export TENANT_GROUP_CLAIM='tenant_groups'
export TENANT_A_GROUP='TENANT_A_ENTRA_USERS'
export TENANT_B_GROUP='TENANT_B_KEYCLOAK_USERS'
export API_PORT=18081
python tenant_api.py
```

This assumes the **session-modified** toolkit file: configurable membership claim and comma-separated client allowlist. Its original distributed version had one client and the groups claim; the user applied two small local changes and re-ran 15 unit tests. The current GitHub documentation does not upload or claim byte-for-byte parity with the workstation code.

### 09 — JML and Python automated regression

Existing repository already demonstrates Salesforce lifecycle automation; this newer lab demonstrates targeted read-only configuration discovery, REST provisioning/lifecycle/link verification, signed token validation and local unit tests. The project is **not** an automated Terraform tenant clone or comprehensive JML automation suite.

- Initial and after-modification Python `unittest -v` output: 15 tests passed. Twelve authorization cases, three safety cases; synthetic RSA test keys, no live token needed. See test matrix.
- Read-only helpers: `inventory`, `user`, `idp`, `logs`. The helper `provision` is dry-run by default and explicitly guarded for staged creation. Actual REST writes in this session were separately confirmed in short scripts or UI.
- Live 8 assignment checks; 6 endpoint probes (4 signed-token authorizations and 2 no-token checks). These observations are not an additional fully automated 29-test live regression.
- JML joiner: staged user reuse and explicit federation association. Leaver/restoration: AD disable/import, deprovision, re-enable/import, re-link. Mover-driven federation group entitlement and a robust repeatable CI workflow are still to be built.
- Reuse the existing repository's prior Salesforce [live API evidence](../../live-api-results.md) and [manual lab report](../../lab-results.md) for separate lifecycle scope. Do not inflate federation POC coverage with unrelated app tests.
- Next implementation: parameterize organization and logical tenant/provider labels; discover new IDs, generate a dry-run diff, back up redacted baseline, allowlist exact synthetic users, confirm each mutation, poll status and System Log, run live tests with fresh tokens, and restore on approved rollback. Preserve manual interactive MFA; don't automate credentials or bypass security.

## 4. Troubleshooting and L3 diagnostic evidence

| Observation | Diagnosis / action performed | Remaining qualification |
|---|---|---|
| Token generation blank screen; public issuer DNS failure | Local Keycloak and Nginx discovery both 200; tunnel hostname DNS failed. Started new Quick Tunnel and corrected proxy/IdP URLs | Temporary hostname not suitable for durable issuer; use a stable authorized TLS endpoint for a long-lived design |
| Hostname changed in host nginx.conf but container showed old name; HTTP 403 | Single-file read-only bind mount held old inode after sed -i replacement. Container restart refreshed mount. Later in-place Python update preserved inode with timestamped backup, syntax check and reload | Do not restart other lab services; retain exact Host allowlist |
| IdP JWKS accidentally configured to token endpoint | Compare exact configured endpoint to discovery (not just hostname prefix). Correct JWKS to /certs, verify keys response | Never consider prefix-only validation sufficient |
| Incorrect endpoint property key caused KeyError | Inspected returned Okta endpoint keys; actual userInfo casing differs from discovery userinfo_endpoint | Map each field explicitly |
| Public admin path blocked | /admin/ returned 403, discovery and certs 200 | Public ingress limited to required tenant realm endpoints/resources; not a full penetration test |
| Local API connection refused | Listener stopped; reactivated virtualenv and restarted only local API | Confirm ss/listener & no-token 401 before investigating JWT |
| OAuth user_not_assigned | App assignment mismatch; use correct authorized client | Expected negative for wrong-tenant access |
| OAuth no_matching_policy | Authorization server rules didn't match group/flow/scope; added targeted rules rather than weakening global policies | Distinct from app assignment failure; review remaining rules |
| OAuth invalid_state | Restart OAuth request with fresh state and isolated browser session | Observed failure, no forensic root cause established |
| AD disabled but central ACTIVE | Lifecycle import had not yet reconciled; trigger approved manual import and inspect status/events | Sync latency, not proof of permanent bypass |
| AD restore missing external link | Verify underlying identity and explicitly relink; new token validated | Link restoration not automatic in tested path |
| AD group discrepancy after restore | Investigated AD and Okta memberships and APP_GROUP source | Open issue; no confirmed root cause |
| Claim evaluation failures | System Log showed user_claim_evaluation_failure for unused/missing attributes; tokens still granted with required verified claims | Map/validate required attributes later; do not treat warnings as resolved |
| Entra SAML unknown profile attribute event | Later SAML sign-in and token issuance success; inspect mappings | Root cause of earlier warning not established |
| Fresh REST create 400 | Free-org email restriction; switched to staged account reuse | Fresh create test remains blocked |
| AD agent connectivity FAILURE | Health/service review prior to further lifecycle test | Service running alone not proof of successful import; later import success independently observed |

### Evidence collection (read-only, workstation only)

```bash
cd ~/projects/okta-rapid-poc
source .venv/bin/activate
export OKTA_ORG='https://YOUR-OKTA-ORG.okta.com'
read -rsp 'Lab Okta API token: ' OKTA_TOKEN; echo
export OKTA_TOKEN
python iam.py inventory
python iam.py logs --minutes 120
python -m unittest -v
unset OKTA_TOKEN
```

Use authorized narrowly scoped credentials, never commit tokens or reports. Evidence should record testcase ID, time and timezone, requested client, expected identity, relevant status/HTTP code, rule/IdP/app display name, and sanitized System Log outcome. Store original correlation identifiers privately. Check actual module CLI help before using any environment variable; the helper expects OKTA_TOKEN, while some one-off scripts used OKTA_API_TOKEN.

## 5. Regression and portability checklist for a replacement org

1. Capture existing inventory and policy order read-only before expiry; it is documentation, not a restorable tenant backup.
2. Preserve authorized test users, original groups, unrelated assignments, lifecycle source, MFA and break-glass admin access. Do not change directory-wide import safeguards to force tests.
3. Discover new IDs by unique logical names and verify issuer/redirect/credentials separately. Never copy old tenant IDs or assume feature entitlement.
4. Recreate small lab-scoped resources (IdP, group, app assignment, routing rule, scope and claim) with dry-run/approval. Avoid unconditional Terraform apply on the existing org.
5. Check reachable TLS discovery, exact issuer and endpoint match; keep local admin and resource API private.
6. Execute matrix positives/negatives with fresh user sessions and authorized synthetic identities; verify actual events and token signatures locally.
7. When doing lifecycle writes, save baseline and restore only the specific original authorized identity. Repeat group and app/link readbacks; mark unfinished restoration explicitly.
8. Before publishing evidence, scrub tokens, secrets, cookies, emails, private certificates, IPs, tenant URLs, IDs and any employer data. Do not commit raw logs, screenshots or full exported configuration. Revoke any credentials accidentally shared.

## 6. Interview discussion points

- **Provisioning vs authentication vs authorization:** upstream credential validation can be external, the central AD-sourced account is the lifecycle authority, central Okta policy adds MFA, and app/API permissions remain separate.
- **JIT vs REST pre-provisioning:** JIT allows approved first sign-in creation; manual or REST pre-provisioning plus verified explicit linking is an alternative when creation is disabled. The lab validated staged reuse and noted the free-org new-create restriction.
- **Collision prevention:** tenant-qualified login and trusted issuer/subject correlation; no broad linking based only on email.
- **OIDC vs SAML:** both upstream protocols observed with Entra; central downstream OAuth clients receive central tokens. Rule priority and application assignment are separate decisions.
- **401 vs 403:** missing/untrusted access token vs authenticated caller lacking required tenant scope/group. Cross-tenant app launch can also fail before any code/token is issued.
- **Leaver security:** AD disable must propagate to central account, links and assignments. Existing bearer JWT lifetime requires separate control; pre-expiry revocation was not proven.
- **L3 troubleshooting:** inspect DNS/transport before identity policies; compare discovery endpoint semantics, then IdP association, assignment, AS policies, token claims and API result. Use System Log correlation; do not weaken authentication to remove errors.
- **Automation:** small read-only Python tooling and local negative tests provide repeatable evidence. Next scope is declared tenant configuration and guarded automation; Terraform/CI work is planned, not claimed.
- **Production distinction:** this is a personal multi-tenant lab with two resource groups and three configured inbound integrations. Partner Okta, product-specific Broker Mode, production data partitioning, stable hosting, high availability, load/security testing and full JML CI are not demonstrated.

## 7. Reference material for future implementation

The following are the reference resources used in the original toolkit plan; refer to the currently applicable product documentation before changing a live org.

- [Okta external IdP — Entra](https://developer.okta.com/docs/guides/add-an-external-idp/entra/main/)
- [Okta-to-Okta inbound federation guide](https://developer.okta.com/docs/guides/add-an-external-idp/oktatookta/main/)
- [Okta System Log API](https://developer.okta.com/docs/api/openapi/okta-management/management/tags/systemlog)
- [Okta authorization servers](https://developer.okta.com/docs/concepts/auth-servers/)
- [Okta access-token validation in Python](https://developer.okta.com/docs/guides/validate-access-tokens/python/main/)
- [Okta Terraform provider source and resource documentation](https://github.com/okta/terraform-provider-okta)
- [Okta Python SDK](https://github.com/okta/okta-sdk-python)
- [Keycloak official documentation](https://www.keycloak.org/documentation)

No remote IAM configuration, credential, or raw evidence is included in this documentation commit.
