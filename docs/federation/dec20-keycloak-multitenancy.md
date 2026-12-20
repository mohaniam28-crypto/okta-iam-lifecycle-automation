# Multi-tenant federation — Dec 20 checkpoint

**Lab date:** 2026-12-20 (IST)  
**Scope:** Personal hands-on POC; not a production deployment. Extends the Dec 19 [federation lab](README.md).  
**Evidence:** Operator-supplied terminal output, screenshots, Okta API responses and System Log excerpts. All identifiers below are sanitized aliases; no raw credentials or session artifacts. This checkpoint supersedes the older "Keycloak planned" and "identical email pending" statuses, not the historical evidence.

## 1. Architecture and trust boundaries

```mermaid
flowchart LR
  AD["Corporate AD"] <-->|"AD Agent / delegated auth"| OK["Central Okta Identity Engine"]
  A["Customer A: Microsoft Entra ID"] <-->|"Inbound OIDC"| OK
  B["Customer B: Keycloak tenant-b"] <-->|"Inbound OIDC via HTTPS proxy"| OK
  OK <-->|"Downstream OIDC code flow"| P["Postman test client"]
  OK --- UD["Universal Directory / JIT / tenant groups / MFA"]
  C["External Okta: planned"] -.-> OK
```

AD delegated authentication and Entra SAML/OIDC were exercised in the Dec 19 lab; today added Keycloak OIDC and matching-email identities. AD is a potential authoritative employee directory, not necessarily the source of truth for unrelated customers. Central Okta issues its own tokens; upstream and downstream OAuth clients, secrets, callbacks and authorization transactions are distinct. Authentication (prove identity), provisioning (create/manage accounts), and authorization (grant access) are independent.

### Environment

- Windows + WSL2 Ubuntu; Docker Keycloak 26.4 in the existing day1 IAM lab.
- Keycloak realm `tenant-b`; confidential OIDC client `central-okta-federation`; standard authorization code flow.
- Nginx reverse proxy container `okta-federation-proxy`, host loopback port 18080; Cloudflare quick tunnel from Windows. Local Keycloak administration remains on localhost:8080. Ephemeral public hostname is deliberately omitted. Keep only required realm/login/static resources exposed.
- Central Okta trial, Entra single-tenant app `Central_Okta_Federation`, downstream existing confidential web app `IAM_Workflows_OAuth_Web`; Postman authorization code flow.

## 2. Keycloak ingress and OIDC setup

1. In realm tenant-b, configure confidential client authentication and standard flow. Register exact redirect URI `https://{oktaOrg}/oauth2/v1/authorize/callback`. Keep the secret in protected local storage; no broad redirect wildcard.
2. Verify local TCP listener: Windows PowerShell `Test-NetConnection 127.0.0.1 -Port 18080` returned True. This is not a Bash command; from WSL use curl or nc.
3. Start temporary tunnel in Windows: `cloudflared tunnel --url http://127.0.0.1:18080`. Keep process running while testing. Register the generated hostname in proxy configuration. Ensure upstream forwarded host/proto yield external HTTPS URLs, and Keycloak trusts only the intended proxy; validate actual effective config.
4. Nginx initially rejected the long hostname with `could not build server_names_hash`. Setting `server_names_hash_bucket_size 128;` in HTTP context corrected validation. Run `docker exec okta-federation-proxy nginx -t` before `docker exec okta-federation-proxy nginx -s reload`. A failed test must not be reloaded. Set `PUBLIC_URL=https://<current-tunnel-host>` before curl; earlier HTTP 000 probes had no usable base URL.
5. Confirm discovery and JWKS. Observed discovery returned the public HTTPS issuer and matching authorization/token/JWKS/UserInfo endpoints.

| Public probe | Observed HTTP |
|---|---:|
| /realms/tenant-b/.well-known/openid-configuration | 200 |
| /realms/tenant-b/protocol/openid-connect/certs | 200 |
| /admin/ | 403 |
| /realms/master/.well-known/openid-configuration | 403 |
| /realms/automation-lab/.well-known/openid-configuration | 403 |

These five probes verify the tested paths only, not exhaustive ingress hardening. Quick tunnels lack production availability guarantees; use a controlled stable DNS name and named tunnel or private secure ingress for production. If the hostname changes, update proxy and all registered upstream issuer/endpoints together. Stop exposure when done; do not commit live hostnames or unreviewed configs.

### Central Okta inbound settings
Security > Identity Providers > Add OpenID Connect IdP.

| Field | Customer A | Customer B |
|---|---|---|
| Name | Customer_A_Entra_ID | Customer_B_Keycloak_ID |
| Usage | SSO only | SSO only |
| Issuer | https://login.microsoftonline.com/{entraTenantId}/v2.0 | https://{publicHost}/realms/tenant-b |
| Authorization/token/JWKS/UserInfo | Tenant-specific discovery (see [OIDC](oidc.md)) | Discovery endpoints under /protocol/openid-connect/ |
| Client | Entra app credential | central-okta-federation credential |
| Scopes | openid profile email | openid profile email |
| Match against | Okta Username | Okta Username |
| Desired auto linking | DISABLED | DISABLED (API confirmed) |
| JIT | AUTO | AUTO (API confirmed) |
| JIT group | TENANT_A_ENTRA_USERS | TENANT_B_KEYCLOAK_USERS |
| Profile source / trust claims | Off (desired; verify config) | false / false (API confirmed) |

Do not assume transformed username matching or account linking settings from the UserInfo output; verify actual IdP policy for both providers. For Keycloak discovery, token URL ends in /token, auth in /auth, JWKS in /certs, UserInfo in /userinfo.

### Username and profile mapping
In each IdP authentication settings set username expression and in Directory > Profile Editor > IdP-to-Okta mapping set login on user creation only:

| Attribute | Customer A | Customer B |
|---|---|---|
| IdP username | idpuser.email + ".tenant-a.example.test" | idpuser.email + ".tenant-b.example.test" |
| Okta login mapping | appuser.email + ".tenant-a.example.test" | appuser.email + ".tenant-b.example.test" |
| Okta email mapping | appuser.email | appuser.email |

First Alice Keycloak's login was plain email even though IdP username transformation was configured. Added explicit create-only profile mapping and manually updated the existing Okta login; retained the original user ID and primary email. Subsequent Bob JIT creation and new Alice Tenant A both demonstrated the intended login format. Do not bulk-overwrite existing accounts.

The lab namespace is illustrative, not a production immutable identifier. For identity correlation use the validated upstream issuer and subject (or tenant + immutable directory object ID where appropriate), stored identity links, and a trusted tenant ID. Email can change and may not be emitted; never authorize by email alone. For Alice Tenant A use a separate Entra UPN under the verified onmicrosoft domain and set contact email to the synthetic shared address; `email` optional ID token claim was configured and runtime Okta UserInfo confirmed the resulting email. Using contact email as Entra sign-in name failed as expected; actual UPN worked.

## 3. Downstream token flow
Postman -> central Okta /authorize -> selected upstream IdP -> Okta /authorize/callback -> central policy/MFA -> Postman callback -> central /token -> /userinfo. Use an isolated login session and fresh unpredictable state, nonce where supported, and PKCE S256 where supported/configured. PKCE independent negative tests remain pending.

| Postman field | Setting |
|---|---|
| Grant | Authorization Code |
| Callback (browser) | https://oauth.pstmn.io/v1/browser-callback |
| Callback (embedded) | https://oauth.pstmn.io/v1/callback |
| Authorization URL | https://{oktaOrg}/oauth2/v1/authorize |
| Access token URL | https://{oktaOrg}/oauth2/v1/token |
| Client authentication | HTTP Basic (existing confidential client) |
| Scope | openid profile email |
| Advanced Auth Request | idp={selectedOktaIdpId}, prompt=login |

Register exact redirect URI used by client. Use downstream Okta client ID and active secret, not Keycloak/Entra secret. Use access token for GET /oauth2/v1/userinfo. Management APIs require appropriate grants and admin privileges; identity-only token returned 403 for IdP users management endpoint. Do not grant administrative rights to test users merely to bypass 403.

Read-only management verification (use authorized management token, never raw output in repo):
- GET /api/v1/idps/{idpId} (policy and endpoint config)
- GET /api/v1/idps/{idpId}/users (identity links, upstream external IDs)
- GET /api/v1/users/{userId} (status and profile)
- GET /api/v1/users/{userId}/groups (tenant membership)
- GET /api/v1/logs with appropriate filters (lifecycle, auth, policy outcomes)
Use endpoint-specific scopes/admin roles; paginate and redact locally. Keycloak association API was verified for Alice. New Alice Tenant A link/group and correlated lifecycle logs still to be captured.

## 4. Sanitized runtime evidence

These rows reproduce claim relationships from actual supplied UserInfo responses; aliases replace real Okta subjects.

| Identity | sub alias | email | preferred_username |
|---|---|---|---|
| Alice Keycloak | OKTA_USER_B1 | alice@shared.example.test | alice@shared.example.test.tenant-b.example.test |
| Bob Keycloak | OKTA_USER_B2 | bob@shared.example.test | bob@shared.example.test.tenant-b.example.test |
| Alice Tenant A (Entra) | OKTA_USER_A1 | alice@shared.example.test | alice@shared.example.test.tenant-a.example.test |

All three UserInfo responses returned name/profile attributes and email_verified=true; that downstream claim does not independently prove ownership of the synthetic email or upstream MFA. Alice Keycloak used a passkey instead of the failed Windows Okta Verify setup. Bob reached authenticator enrollment and token generation succeeded after manual recovery. Alice Tenant A reached Microsoft Authenticator registration (timeout initially, token generation later reported); exact completed MFA method/log correlation remains to be captured.

Result: identical email and distinct central subjects and usernames proven for the two Alice accounts. No cross-tenant app/data authorization result yet. Save actual evidence privately, not in Git.

## 5. RCA: failed JIT activation and safe recovery

**Impact:** Bob created in STAGED state; subsequent federation returned 400 access_denied / User status is invalid. No need to modify OIDC credentials or profile mappings.

| IST time, Dec 20 | Event | Result |
|---|---|---|
| 10:07:28 | user.lifecycle.create | SUCCESS |
| 10:07:28 | user.lifecycle.activate | FAILURE |
| 10:10:50 | Authenticate user via IDP | FAILURE: Invalid User Status |

Expanded activation event: `debugContext.debugData.ErrorMessage = Maximum active user count exceeded`. This is the confirmed primary blocker. At one point People showed 9 ACTIVE accounts; exact internal counting/timing was not established. Later trial usage indicator showed 8 of 10 active users after capacity was freed. Retry did not automatically activate the existing staged account. Manual activation followed by authentication and token/UserInfo success preserved Bob's original subject ID. No delete/unlink required.

**Remediation:** Verify actual entitlement and capacity; deactivate only confirmed unused disposable accounts after reviewing downstream deprovisioning impact, or request additional entitlement. Activate existing staged account deliberately; verify group/app access and inspect lifecycle logs. Fresh Alice Tenant A token demonstrates an additional newly identified user but automatic activation is not marked fully verified until creation/activation events are correlated.

**Prevention:** monitor capacity, distinguish staged vs active, alert on lifecycle failures, and reconcile partial provisioning without blindly recreating users. In production avoid creating duplicate users or bypassing MFA. Lab trial showed 7 days left at the time of capture; plan expiry must be managed separately.

### Other troubleshooting results

| Symptom | Diagnosis / corrective action | Status |
|---|---|---|
| Nginx hostname hash failure | Increase bucket size; validate before reload | Resolved |
| HTTP 000 probes | Set valid PUBLIC_URL; confirm tunnel alive | Resolved on retry |
| 400 invalid_request redirect URI | Register exact Postman callback, including browser-callback variant | Resolved |
| 400 user not assigned | Assign intended JIT group to downstream app | Resolved for shared test app |
| Windows Okta Verify setup failure | Passkey worked for Alice Keycloak; Verify root cause unresolved | Workaround |
| 401 invalid_client at central /token | Correct downstream app secret; old secret deactivated | Resolved; not controlled zero-downtime rotation |
| 403 IdP management API | End-user scope insufficient; separate authorized management credentials | Explained / API subsequently returned data |
| Entra unknown sign-in username | Use actual Entra UPN, not synthetic email | Resolved |
| Microsoft Authenticator registration timeout | Retry fresh registration; token subsequently generated | Login recovered; method log pending |

## 6. Architecture alternatives (design notes, not executed today)

| Model | Provisioning | Authentication | Access / lifecycle |
|---|---|---|---|
| JIT (current) | Create on first successful federation | Inbound OIDC/SAML | Central groups/policies; separate offboarding |
| Pre-provisioned | AD import, supported provisioning or approved Users API | Explicit verified external link + inbound federation | Disable JIT and automatic linking, reject unknown identities |
| AD-authoritative | AD agent import, lifecycle sync | AD delegated or linked external IdP | AD status synchronized into Okta; revoke sessions/tokens and downstream access separately |
| Hub and spoke | Local tenant source, JIT or pre-provisioning | Upstream tenant IdPs | Central app policies and tenant authorization |
| Federation Broker Mode | Independent of inbound provisioning | Normal federation | Okta feature for custom downstream apps without explicit app assignment; app policies control access; limitations include no SCIM provisioning on that app |
| Native central Okta | Manual/API/import | Okta authenticators | Central policies and LCM |

Use the IdP users link API for pre-provisioned accounts only after validating tenant and immutable external subject. Never enable broad email-based automatic linking merely for convenience. For AD authoritative design, ensure upstream authentication cannot re-create a terminated account; test disabled status, existing sessions and token expiry/revocation independently. Same-email IdP discovery needs trusted tenant context/app route, not email-domain-only routing. Explicit IdP selection is not authorization.

## 7. Next tests — not performed

| ID | Scenario | Expected |
|---|---|---|
| ISO-01 | Alice Entra -> Tenant_A_Portal | Allow; correct subject |
| ISO-02 | Alice Keycloak -> Tenant_B_Portal | Allow; correct subject |
| ISO-03 | Alice Entra -> Tenant_B_Portal | Deny; no code/token for target |
| ISO-04 | Alice Keycloak -> Tenant_A_Portal | Deny; no code/token for target |
| ISO-05 | Verify tenant-specific group / app membership and IdP association | Correct one-tenant assignment |
| JIT-01 | Correlate new Alice Tenant A create, activate, federation and token events | Success, no admin intervention |
| PRE-01 | Pre-create approved user, link immutable upstream ID, JIT disabled | Existing user signs in |
| PRE-02 | Unknown user with JIT disabled | Rejected; no new central record |
| AD-01 | Controlled AD-authoritative offboarding and external federation | Denied; verify lifecycle/session effects |
| ROUTE-01 | App-specific IdP routing for shared email | Correct upstream provider |
| FBM-01 | Dedicated test app in Federation Broker Mode | Policy-based allow/deny, no explicit assignments |
| API-01 | JWT issuer/audience/signature/expiry validation and tenant-aware API authorization | Cross-tenant resource access denied |
| AUTO-01 | Python/Pytest read-only regression + guarded lifecycle tests | Repeatable evidence, sanitized reports |

For ISO-01 through ISO-04 create two new OIDC confidential web clients (Authorization Code, exact Postman callback), assign only the corresponding tenant group (no Everyone or direct cross-group assignment), keep existing authentication policy. Use target client credentials and authenticating user's upstream IdP ID independently in each run. Verify central logs and fresh session; negative result must be app-access denial, not a wrong secret, callback or IdP. No additional users needed for those four tests. Do not enable Federation Broker Mode on these initial assignment-based clients.

## 8. Selected official references

- [Okta inbound enterprise Entra IdP](https://developer.okta.com/docs/guides/add-an-external-idp/entra/main/)
- [Okta explicit IdP user link](https://developer.okta.com/docs/api/openapi/okta-management/management/tags/identityproviderusers/other/linkusertoidentityprovider)
- [Okta IdP discovery and routing](https://help.okta.com/oie/en-us/Content/topics/security/identity_provider_discovery.htm)
- [Okta AD import settings](https://help.okta.com/en-us/Content/topics/directory/ad-agent-configure-import.htm)
- [Okta Federation Broker Mode](https://help.okta.com/oie/en-us/content/topics/apps/apps-fbm-main.htm) and [limitations](https://help.okta.com/en-us/Content/Topics/Apps/apps-fbm-known-issues.htm)
- [Okta System Log query](https://developer.okta.com/docs/reference/system-log-query/)
- [Okta Integrator Free Plan limits](https://developer.okta.com/docs/reference/org-defaults/) (separate from trial; trial capacity observed directly)
- [Microsoft ID token claims](https://learn.microsoft.com/en-us/entra/identity-platform/id-token-claims-reference)
- [Cloudflare quick tunnels](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/)

## 9. Resume / interview framing

Designed and implemented a personal central Okta multi-IdP federation POC with Entra and Keycloak inbound OIDC, JIT provisioning, tenant-aware profile mapping, central authenticator enforcement and same-email identity separation. Diagnosed a staged-user activation failure with System Log evidence and recovered the existing identity. Application and API authorization isolation, pre-provisioned federation, and AD-authoritative lifecycle variants are planned, not production accomplishments.
