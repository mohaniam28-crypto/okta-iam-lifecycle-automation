# Inbound Entra SAML
The same Entra tenant can expose SAML and OIDC to central Okta as separate trust configurations; the downstream app may still use OIDC.

## Configure
1. Entra > Enterprise applications > New application > Create your own application (non-gallery): `LAB_Central_Okta_SAML`. Choose SAML SSO.
2. Okta > Security > Identity Providers > Add SAML 2.0 IdP. Lab: `LAB_Entra_SAML_IdP`. Obtain/retain its generated ACS and audience/entity ID, then populate Entra Basic SAML Configuration. If initial setup requires metadata first, use tenant metadata to initialize and replace with the correct app signing certificate after saving the enterprise app. Do not treat tenant-level and app-level certs as interchangeable.
3. Entra: set Identifier and Reply URL from that exact Okta IdP trust; assign the intended test user/group.
4. Download app Certificate (Base64) or inspect app federation metadata. Import the correct public signing certificate into Okta. Never transfer private keys. Compare fingerprint and validity privately.
5. Configure attributes/claims, save both parties, verify via API and test both initiation types.

| Okta field | Lab value |
|---|---|
| IdP issuer | https://sts.windows.net/{entraTenantId}/ |
| SSO URL / destination | https://login.microsoftonline.com/{entraTenantId}/saml2 |
| SP audience / Entra Identifier | https://www.okta.com/saml2/service-provider/{spEntityId} |
| ACS / Entra Reply URL | https://{oktaOrg}/sso/saml2/{samlIdpId} |
| ACS mode | Trust-specific / INSTANCE |
| Signing certificate | Entra enterprise app's active public certificate |
| Request binding | HTTP REDIRECT |
| Sign requests | Yes; SHA-256 signature |
| Request digest (configured) | SHA-1 (legacy; review SHA-256 compatibility) |
| Response verification | Response or Assertion; SHA-256 |
| Allowed clock skew | 120 seconds |
| IdP usage / trust claims | SSO only / false |
| Match persistent NameID | enabled; actual NameID not persistent |
| Match expression / attribute | idpuser.subjectNameId / USERNAME |
| JIT / fallback | disabled / redirect to Okta sign-in |
| Auto-link | final AUTO restricted to TENANT_A_ENTRA_USERS; excludes admins |

## Claim mapping (final verified changes)
In Entra > Attributes & Claims > Add new claim; use the short name with empty namespace for these custom claims. In Okta Directory > Profile Editor > LAB_Entra_SAML_IdP User, set external attribute names to match exactly, and map to Okta user profile as appropriate. Existing Okta profile source remained unchanged.

| Claim | Entra source | IdP profile attribute | Result |
|---|---|---|---|
| NameID (Unique User Identifier) | user.userprincipalname | subjectNameId | username matched |
| email | user.userprincipalname (lab) | email | populated |
| firstName | user.givenname | firstName | populated |
| lastName | user.surname | lastName | populated |

Original Microsoft qualified claims (givenname, surname, emailaddress, name and other Microsoft claims) remained in the assertion. Their names differ from short custom names. Additional unmapped attributes still produced `Unknown Profile Attribute` immediately before successful SAML authentication; exact remaining attribute not isolated. This warning was non-blocking in the final trace. Verify profile mapping for new users separately; JIT was disabled for this connection. UPN is not always a verified deliverable email; select attributes appropriate to the real identity model.

Actual SAML NameID was emailAddress format, not persistent. Enabling Persistent NameID matching alone does not convert it. To use stronger matching, configure stable persistent NameID at IdP and test link migration with approved users.

## SP-initiated (verified federation into Okta Dashboard)
1. Fresh private browser window; start at central Okta user-facing sign-in or explicitly routed application (not admin URL).
2. Enter the intended user identifier; narrow SAML discovery rule wins over OIDC domain rule.
3. Okta sends AuthnRequest to Entra SSO URL; Entra authenticates and posts SAMLResponse to trust-specific ACS.
4. Okta validates assertion and links user, evaluates local policy and challenges for Okta Verify.
5. Dashboard SSO succeeds. Confirm the SAML success event, not just Dashboard appearance.

```mermaid
sequenceDiagram
 participant B as Browser
 participant O as Okta SP / hub
 participant E as Entra IdP
 B->>O: request Dashboard and identify user
 O-->>B: redirect signed AuthnRequest
 B->>E: SAMLRequest and RelayState
 E-->>B: SAMLResponse form
 B->>O: POST ACS
 O->>O: validate, match account, local MFA
 O-->>B: Dashboard session
```
Trace: AuthnRequest observed, redirect signature algorithm RSA-SHA256, signature present, RelayState present; response Success and InResponseTo matched the request. Exact RelayState equality was not established in the prior trace analysis; do not claim end-to-end state validation. No independent signature cryptographic validation performed. Browser CSP/unload warnings did not block the verified final login.

## IdP-initiated (verified inbound SAML)
Open Entra My Apps as assigned test user, launch enterprise app or use Entra test sign-in as that user. Entra sends unsolicited SAML response to Okta ACS; no preceding Okta AuthnRequest necessarily exists. Confirm allowed initiation mode, issuer, audience, time window, signature, account link and local policy. IdP-initiated flow may use configured RelayState for return destination; only allow approved destinations. A successful Entra test by itself does not prove Okta success. Prior early tests fell back to Okta FastPass after SAML errors; final SAML success explicitly logged at 23:30 and 23:34 IST.

## Troubleshooting
| Symptom | Investigation / resolution |
|---|---|
| Bad request / invalid SAML assertion | Verify exact ACS, entity ID, issuer, certificate, dates, binding, response signature. Lab replaced initial certificate with app-specific cert; exact original assertion validation failure not isolated. |
| User Not Found / transformed username failure | Compare received NameID and directory login, persisted account-link policy, group and exclusions, JIT behavior. Lab changed DISABLED to restricted AUTO. |
| Unknown Profile Attribute | Match incoming claim names and namespace with IdP profile external attributes. Review remaining unmapped claims; do not assume fatal if later success. |
| Guest account #EXT# | Check intended account and guest mapping; avoid broad auto-link or guest-to-employee conversion. |
| Login succeeds with Okta but no SAML success event | Fallback/native sign-in possible; inspect correlated System Log and network trace. |
