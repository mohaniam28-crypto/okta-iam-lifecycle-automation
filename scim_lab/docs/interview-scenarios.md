# IAM engineering scenario-based interview preparation
**Mohana Prasad | Senior IAM / Okta engineering | 9 December 2026**

Use these scenarios for architecture interviews, L3 support/RCA, design
reviews and freelance discovery. Describe actual lab evidence as lab work.
Use professional QA/automation experience for transferable skills; do not
claim the lab was a production customer deployment.

## 1. Two-minute project explanation
I built a small SCIM 2.0 service in Python/FastAPI backed by SQLite, exposed it
temporarily over HTTPS and configured an Okta provisioning connector. Unlike
a simple SSO integration, the target had a user/group lifecycle with stable
IDs. I tested individual provisioning, profile sync, deactivate/reactivate,
Group Push and department-driven joiner/mover/leaver/rehire. I also confirmed
an existing-account match and a new account during inbound import. I used
Postman, Okta System Logs and 13 isolated automated tests for validation.
For an operational scenario, I stopped the origin, observed the failed
assignment, restarted it and verified successful provisioning with no
remaining task errors and all earlier users preserved. Separately, I set up
Windows AD, imported users/groups into Okta and verified delegated auth.
The next engineering steps are production hardening, deeper AD-driven JML
evidence and full authorization enforcement.

## 2. Provisioning and JML scenarios

### 1. SSO succeeds but the application reports no user.
**Answer:** Authentication and provisioning are separate. Check assignment,
app username mapping, connector credential, Create Users setting, failed tasks,
GET username filter, POST result and target record. Some apps support JIT,
others require SCIM or administrative creation. Evidence: Priya's query and
POST 201 followed by a verified record.

### 2. Okta tries to provision an existing target account.
**Answer:** Look up by exact configured unique attribute. Stable target ID
should be linked to the existing user rather than creating a second resource.
Check filter format and normalization; duplicates return 409 in this lab.
If two possible identities exist, stop and review. Do not match by display
name alone. Evidence: Reconciliation exact-match import and unchanged ID.

### 3. POST may have succeeded but its response was lost.
**Answer:** A retry can duplicate the resource. Reconcile by unique username
and verify immutable ID; retry create only if confirmed absent, handle 409
as a signal to look up and verify ownership. Bound retries and log correlation.
Lab demonstrated case-insensitive duplicate rejection and outage recovery;
lost-response injection was not separately tested.

### 4. Why use PUT and PATCH?
**Answer:** PUT replaces a resource representation; PATCH changes selected
attributes. Client/template behavior varies. In the lab profile update used
PUT and status/membership changes used PATCH. Preserve server ID and created
timestamp. User PATCH implements a replace subset; groups support selected
add/remove/replace operations. Full RFC semantics require further testing.

### 5. User leaves but downstream access stays active.
**Answer:** Verify profile source and rule evaluation, app unassignment,
Deactivate Users setting, task success, SCIM active=false, group cleanup and
target-local session/token policy. Do not equate active=false with revocation
of every session. Lab: Arjun became inactive after application entitlement
removal while Okta account stayed active.

### 6. Rehire produces a new account instead of reuse.
**Answer:** Keep the deactivated resource, maintain stable matching keys,
query it before create, reactivate existing ID and restore only current
entitlements. Identity changes need a safe matching strategy. Lab: Arjun
returned to Finance with original ID and creation time.

### 7. Why did the leaver retain the previous department on the SCIM side?
**Answer:** Profile update and app unassignment are asynchronous. Once access
is removed, subsequent profile sync may stop. Define the actual acceptance
criterion: inactive and no relevant access. If final HR status must be stored,
sequence the profile update before unassignment and verify the update.

### 8. How do you prevent provisioning the wrong population?
**Answer:** Scope groups/rules narrowly; preview and sample users; use
separate sandbox tenant and synthetic users; audit changes; stage rollouts.
In this lab rules were scoped to one test login and allowed departments.

## 3. Group Push, access and reconciliation

### 9. Why separate app assignment and Group Push groups?
**Answer:** Assignment controls application entitlement; push groups map
downstream memberships. Okta does not support using the same group for both.
Provision members first; push membership afterward. Lab: SCIM_ASSIGN_Lab and
SCIM_PUSH_Finance / Engineering_V2 were distinct.

### 10. Group exists but user membership is missing.
**Answer:** Confirm the user is active, app-assigned and provisioned; verify
target ID, push link status and PATCH response. Check task and System Log,
then repush if appropriate. A SCIM member value references target ID, not
an arbitrary Okta user ID.

### 11. A group rename creates an unexpected duplicate.
**Answer:** Inspect both names and IDs and the push linkage. Rename should
retain original target ID where connector supports it; deletion and recreation
produce new IDs. In the lab the original group was renamed, deleted and
later recreated; the final two Engineering names had separate IDs.

### 12. Employee moves Finance to Engineering.
**Answer:** Verify profile update, rule reevaluation, preserved app assignment,
loss of old membership and addition of new membership. Confirm stable user ID,
active status, and downstream entitlement removal. Lab: Arjun moved with
Finance empty and Engineering_V2 containing him and Priya.

### 13. Inbound import detects a user not in Okta.
**Answer:** Review match criteria, ownership and sourcing rules. If no match,
confirm a new user only if authorized; don't autoactivate by default. Exact
matches should link not duplicate. Lab: 4 confirmed, 0 needing review;
repeat import not explicitly captured.

### 14. Import vs inbound SCIM API?
**Answer:** This lab uses an app connector to read target users into Okta.
That is not Okta's own inbound SCIM API receiving provisioning operations.
Always specify direction, authority and account-matching behavior.

## 4. Operational troubleshooting

### 15. SCIM fails with 401.
**Answer:** Check credential type, Bearer prefix exactly once, expiry/rotation,
header forwarding and correct endpoint. Compare authorized and unauthorized
requests without logging secrets. The lab returned 401 without auth and 200
with correct auth. Do not rotate unrelated API tokens.

### 16. SCIM returns 400 invalidFilter.
**Answer:** Inspect decoded query, quote the comparison value and use the
supported attribute/operator. Example: userName eq "name@corp.example.test".
Putting only an email into filter caused a 400 in the lab. Then verify
totalResults and resource ID, not just HTTP status.

### 17. 502 Bad Gateway during Okta provisioning.
**Answer:** Layered RCA: local process, listening port, local liveness, tunnel
connectivity, public liveness, authenticated SCIM GET, Okta task and audit.
In our controlled outage Uvicorn was stopped while tunnel stayed up. Okta
reported failure; origin restoration and retry produced POST 201, 0 errors.

### 18. How do you validate recovery beyond a green dashboard?
**Answer:** Check downstream active state, unique record, unchanged prior IDs
and expected memberships. Confirm failed task resolved and target persisted.
Lab GET returned five records including one Recovery account. Don't infer
recovery-time SLA without measurements.

### 19. 429 or transient 503 on provisioning at scale.
**Answer:** Respect Retry-After when supplied, bounded exponential backoff
with jitter, rate controls, queue, retry budget, dead-letter escalation and
idempotent reconciliation. Permanent errors need review. This is a proposed
production design, not a measured lab result.

### 20. How would you validate SCIM with automation?
**Answer:** Isolate each test with a temporary DB, deterministic assertions
on HTTP and state, cover lifecycle + negative cases + group retries + atomic
failure. Separate live connector tests from API contract tests. 13/13 tests
passed in unittest and pytest in the user's lab. Add load, race, replay,
schema discovery and conformance tests before production.

## 5. AD integration, federation and authorization

### 21. AD import returns no users or fails.
**Answer:** Check agent registration and service, OU filters, permissions,
DC/DNS/LDAP connectivity, username mapping, required attributes and import
history. Confirm a test user exists in selected OU; inspect agent logs and
Okta System Log. Lab: Alice and six groups imported after troubleshooting.

### 22. User is imported but delegated authentication fails.
**Answer:** Separate directory credential validation from Okta sign-on policy.
Check enabled/locked/expired flags, validate credentials in AD locally,
agent health and System Log. Reset/unlock only when authorized. Lab:
initial local credential verification False, after reset True, AD auth SUCCESS.

### 23. AD delegated auth vs JIT vs password sync?
**Answer:** Delegated auth asks AD to validate credentials; JIT creates/updates
eligible Okta profiles on login under configured policy; scheduled import
reads AD users/groups separately. Password sync is a distinct feature. The
lab verified import and delegated auth, not JIT creation or password sync.

### 24. AD user is disabled but still has an Okta session.
**Answer:** Verify profile sourcing, import/lifecycle timing, Okta user status,
app deprovisioning and session/token revocation policies separately. Test
after an import and validate downstream state. AD commands were demonstrated,
but complete downstream AD-driven JML trace is not independently established.

### 25. SAML vs OIDC vs SCIM?
**Answer:** SAML exchanges signed assertions for federation; OIDC adds
authentication/ID tokens to OAuth, access tokens authorize resource access;
SCIM is lifecycle provisioning over HTTP. They can coexist with independent
failure points. For SAML check issuer, audience, ACS, timestamps, signature,
certificate and NameID; for OIDC check issuer, audience, nonce/state, PKCE,
redirect URI and token validation as appropriate.

### 26. OAuth token generation fails with no_matching_policy.
**Answer:** Check issuer/auth server, client, matching access policy/rule,
grant type, group and scope. A successful sign-in doesn't prove token policy
matches. The prior web-client lab observed this failure then token acquisition
after correcting policy. Do not weaken MFA to bypass the policy error.

### 27. Explain four application types and grants.
**Answer:** Web/confidential: authorization code with client authentication and
PKCE where supported; SPA/public: authorization code + PKCE; native/public:
system browser + authorization code/PKCE; API service-to-service: client
credentials for non-user access. ID tokens are for OIDC clients, not API
authorization. Discuss exact redirect URI and securely handled secrets.

### 28. RBAC vs ABAC vs scopes at a resource API.
**Answer:** RBAC uses roles/groups; ABAC evaluates subject/resource/action/context
attributes; scope constrains delegated permission. Example: require finance.read
AND Finance role AND department=Finance. Verify signed access token (issuer,
audience, algorithm, expiry, signature) before authorization, deny by default.
Earlier lab verified claims preview; don't equate token preview with enforcement.

## 6. Engineering design and leadership

### 29. Design a self-service SSO onboarding portal.
**Answer:** Validate input (SP entity ID and ACS for SAML; client type, allowed
redirects and grants for OIDC); authenticated requester and app ownership;
approved templates; least-privileged Okta management OAuth app; idempotent
create/update; approval for custom scopes/claims; Jira/ServiceNow ticket;
protected secret delivery; audit and rollback. Separate provisioning connector
setup from SSO; require verification before handoff.

### 30. Production readiness and an incident RCA.
**Answer:** Present timeline, impact, scope, evidence, verified cause and
recovery; avoid claiming unsupported causes. For this lab the intentional origin
outage was known; real incidents need correlation. Add stable endpoint, HA,
monitoring, least privilege, secret rotation, backups, recovery tests, change
control, rate limits and security review.

## 7. STAR story — actual live outage
- **Situation:** Need to verify that Okta provisioning recovers when the SCIM
  target temporarily becomes unavailable.
- **Task:** Intentionally simulate an outage for one synthetic account without
  losing existing users.
- **Action:** Checked service liveness, stopped origin only, assigned Recovery
  user, inspected failure audit/task, restarted origin and verified lookup/create.
- **Result:** GET 200 and POST 201 after restoration, assignment errors 1 to 0,
  5 downstream accounts retained including one active Recovery user.

## 8. Rapid-fire technical distinctions
| Term | Correct distinction |
|---|---|
| 401 vs 403 | Missing/invalid authentication vs insufficient authorization |
| 400 vs 409 | Invalid request vs conflict such as duplicate username |
| 201 vs 204 | Created representation vs successful operation without body |
| Authentication vs authorization | Identity validation vs permitted action |
| IdP vs SP | Identity provider vs service provider in SAML |
| ID token vs access token | Authentication claims for client vs authorization credential for API |
| active=false vs delete | Disable/account retained vs remove resource |
| Token preview vs real JWT | Predict claims vs cryptographically verifiable issued token |
| JIT vs SCIM | Login-triggered account creation vs explicit lifecycle protocol |
| Retry vs reconciliation | Repeat operation vs establish correct existing state |

## 9. Questions to ask a hiring manager
- What is the identity source and who owns lifecycle decisions — HR, AD or Okta?
- Which provisioning failure modes and apps account for most IAM incidents?
- How are entitlements mapped and how do you demonstrate access removal?
- Is the engineering focus connector implementation, administration, automation,
  identity governance, or security policy?
- What does a successful first 90 days look like?

## Study references
- https://developer.okta.com/docs/api/openapi/okta-scim/guides/scim-20
- https://help.okta.com/okta_help.htm?id=ext_Directory_Using_Group_Push&type=oie
- https://help.okta.com/en-us/Content/topics/security/enable_delegated_auth.htm
- https://www.rfc-editor.org/rfc/rfc7644
- https://www.rfc-editor.org/rfc/rfc9700
