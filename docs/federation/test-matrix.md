# Test matrix — Dec 19 checkpoint
V = verified from supplied logs/config/API; O = observed or partially evidenced; P = pending. Actual execution of pending cases requires an isolated test environment, authorized users and approved change window.

| ID | Test / expectation | Status | Evidence or gap |
|---|---|---|---|
| OIDC-01 | Entra token exchange succeeds | V | E02 |
| OIDC-02 | JIT active user and tenant A group | V | OIDC API and user/group data |
| OIDC-03 | Okta MFA after external login | V | E02 |
| OIDC-04 | Downstream code and ID/access token grants | V | E02 |
| OIDC-05 | Invalid upstream credential rejects token exchange | O | E01, 401; exact upstream cause unconfirmed |
| OIDC-06 | Missing email handling | O | Remedied; controlled negative test pending |
| OIDC-07 | Verify exact issuer/aud/nonce, JWT signature in client | P | Independent verifier pending |
| OIDC-08 | PKCE S256, wrong verifier, state mismatch, refresh/revoke | P | Separate OAuth controls |
| SAML-01 | Invalid assertion / wrong initial trust rejected | V | E06; precise original cause uncertain |
| SAML-02 | Existing user not auto-linked while linking disabled | V | E07, empty API result |
| SAML-03 | Restricted AUTO creates link to existing Okta user | V | E08 and API |
| SAML-04 | First/last/email correctly mapped | V | E09 and final IdP user profile |
| SAML-05 | IdP-initiated inbound authentication | V | E08/E09 after Entra test |
| SAML-06 | SP-initiated inbound plus local MFA and Dashboard | V | E10, prior trace |
| SAML-07 | Request correlation via InResponseTo | V | Prior trace comparison |
| SAML-08 | Exact RelayState validation / safe target | P | Both legs present, equality uncertain |
| SAML-09 | Unknown attribute warning fully eliminated | P | Still present before success |
| SAML-10 | Reject wrong issuer/ACS/audience, bad signature, replay, expiry | P | Controlled negatives |
| SAML-11 | Persistent NameID migration | P | Current emailAddress format |
| LINK-01 | One person linked to two protocols from same Entra tenant | V | Same central user ID |
| LINK-02 | Two independent IdPs same email, distinct central identities | P | External Okta/Keycloak not connected |
| LINK-03 | Admin/group-excluded and guest cannot auto-link | P | Filter configured; controlled negatives not done |
| LINK-04 | Disable auto-link after linking; existing user still signs in | P | Hardening regression |
| LINK-05 | JIT duplicate, missing/changed email, deactivated user | P | Verify no unauthorized merge |
| ROUTE-01 | Narrow SAML rule selected instead of broad OIDC | V | SP-initiated trace/log |
| ROUTE-02 | OIDC domain route, internal Okta path, default | O | Login success; full rule-by-rule isolated regression pending |
| ROUTE-03 | Explicit idp/tenant selector cannot grant wrong tenant access | P | Negative test |
| AD-01 | Validate AD credentials locally | V | PrincipalContext=True |
| AD-02 | Service running but cloud disconnected | V | 0/1 and agent logs |
| AD-03 | Diagnose invalid_dpop_proof future timestamp | V | E11 |
| AD-04 | Restore NTP and restart agent | V | E12 |
| AD-05 | Delegated password + Okta Verify + token | V | E05 |
| AD-06 | Native FastPass while agent down | O | E03 and user report; strict time correlation incomplete |
| AD-07 | Password-required login fails during controlled agent outage | P | Earlier INVALID_CREDENTIALS not proof of outage |
| AD-08 | Entra OIDC and SAML continue during controlled AD outage | P | Not independently tested |
| AD-09 | Two agents, rolling restart and failover | P | Single agent only |
| AD-10 | Controlled invalid password and audit event | P | E04 observed but not isolated |
| ROT-01 | Entra SAML signing cert controlled rollover | P | R1 |
| ROT-02 | Okta downstream SAML signing cert rollover | P | R2 |
| ROT-03 | Stakeholder SP signing/encryption cert | P | R3; applicability depends on trust |
| ROT-04 | Entra OIDC secret overlap/cutover/retirement | P | R4; earlier corrective replacement only |
| ROT-05 | Downstream confidential client secret | P | R5 |
| APP-01 | Business app assignment and downstream tenant authorization | P | Dashboard/token success insufficient |
| APP-02 | API rejects wrong audience/tenant/resource, revoked access | P | Custom AS and app/API enforcement required |

## Next execution order
1. Confirm final baseline: fresh SAML and OIDC sign-ins and stable links; capture sanitized results.
2. Implement independent test IdP, identical email and tenant-aware mapping; cross-tenant access negatives.
3. Controlled AD outage only on disposable lab: stop agent, confirm disconnected; test password-required user, FastPass policy path, Entra OIDC and SAML. Restart, confirm connected and AD agent SUCCESS; record times and session correlations. No production disruption.
4. Rotation POCs one trust at a time; keep safe rollback and test unaffected tenant.
5. Validate custom authorization server and downstream API tenant controls. Add explicit deprovisioning tests; upstream disabled account, existing local session and downstream tokens are distinct lifecycle concerns.

## Evidence template
```text
Test ID:
Date/time and timezone:
Environment / version:
Precondition:
Steps:
Expected:
Actual:
Status:
Sanitized event names / response status:
Private evidence reference (do not commit):
Cleanup / rollback:
Reviewer:
```
