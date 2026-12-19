# Rotation runbooks — pending controlled tests
These are change procedures, not evidence that rotation was completed. Earlier corrective secret/certificate replacement restored sign-in but did not validate planned overlap, rollback, revocation or outage-free rollover. Verify feature availability, metadata refresh behavior and stakeholder support in the actual org.

## R1 — Entra signing certificate (inbound SAML)
**Owner:** Entra app owner generates and activates; Okta owner updates trust.
1. Inventory app-specific active signing cert, expiry, issuer, ACS, audience and signature mode privately. Open approved change with both owners; capture prior settings and baseline login.
2. Entra enterprise app > SAML Signing Certificate: generate new signing cert, export only public certificate/metadata, verify fingerprint via separate trusted channel. Keep old cert active unless compromised.
3. Okta inbound IdP > Edit > IdP Signature Certificate: pre-stage new certificate alongside old where supported (Okta documentation permits two). Verify correct tenant/app and saved configuration; if overlap not available, schedule coordinated cutover and rollback.
4. Activate new signing cert on Entra; record activation privately.
5. Fresh SP-initiated and IdP-initiated tests; inspect IdP success, account link, claims, MFA, app access, and if authorized verify signature against expected new cert. Monitor failures. Test another unaffected IdP.
6. After observation window, remove retired old trust and old cert in agreed order; confirm new succeeds and retired certificate rejected in controlled test.
7. Rollback: activate still-valid old signing cert and restore prior Okta trust if allowed. Never restore compromised/expired trust; use emergency rotation instead.

## R2 — Okta signs downstream SAML (stakeholder SP)
**Owner:** Okta IAM generates and activates its signing key; SP owner imports public cert and configures trust.
1. Applications > relevant SAML app > Sign On > SAML Signing Certificates. Inventory app-specific active cert and expiration; establish stakeholder contact and maintenance window.
2. Generate new cert, share public cert/metadata and fingerprint via approved channel; stakeholder preloads it alongside old if supported.
3. Activate new Okta signing cert during agreed window. Validate SP and IdP initiation if supported, signature, issuer/audience, assertion claims and downstream authorization.
4. Monitor then retire old trust with stakeholders; keep old cert during overlap only if safe and supported.
5. If stakeholder supports only one cert, coordinated swap may require downtime; rollback jointly. Do not promise zero downtime without dual-key support or reliable metadata refresh.

## R3 — Stakeholder owns SP certificate
The phrase SP certificate is ambiguous. Clarify usage before any changes.
| Certificate purpose | Private key owner | Okta action |
|---|---|---|
| SP signs AuthnRequest | SP owner | If Okta is IdP and validates signed requests, update trusted SP verification cert/configuration before SP begins using new key |
| SP decrypts encrypted assertions | SP owner | If Okta encrypts assertions, import new SP public encryption cert; SP retains corresponding decryption private key and old key during overlap |
| SP signs SLO messages | SP owner | Update relevant signature verification trust where supported |
| SP TLS/HTTPS cert | SP/web infrastructure | Typically not a SAML signing trust update; validate TLS separately |

For inbound federation Okta is SP: its own request-signing certificate may be rotated by Okta IAM, with Entra updating request verification if enforced. In the lab Entra verification certificates were not required; do not assume signed requests were actually enforced there. Stakeholders may own and rotate their certificates without IAM owning their private keys. IAM must coordinate any corresponding public trust changes, verify both ends and own the identity-side change. Confirm feature support and overlap first.

## R4 — Entra OIDC client secret (upstream)
**Owner:** Entra app registration owner and Okta IdP administrator.
1. Inventory secret expiry and credential owner; baseline OIDC login; exclude SAML routing by explicitly selecting intended OIDC IdP for diagnostic test.
2. Create new client secret in Entra; store the one-time Value in approved secret manager. Do not delete existing secret yet unless exposed/compromised.
3. Update Okta inbound OIDC client secret and save. Okta may store only one active credential for this connection, while Entra can retain more than one.
4. Fresh browser OIDC code flow, upstream token exchange, local MFA, downstream token grants. Check no 401. Test independent IdP and ensure same user link.
5. Monitor. Remove old Entra credential after approval; verify fresh login again. Test retired credential only with authorized isolated tooling (do not log either value).
6. Rollback: restore valid old credential from approved vault if permitted; never re-enable compromised credentials. If prior value unavailable, issue replacement and coordinate.
7. Separate from downstream Okta app secret rotation. Do not enter Entra secret in Postman downstream client credential.

## R5 — Downstream Okta confidential client secret
Check app type and configured client authentication first. Public PKCE clients have no client secret. For confidential app, generate/activate new secret where supported, stage in application vault, deploy client configuration, test code exchange, then retire old secret after observation. If dual-secret support is unavailable, coordinate outage/rollback. Existing tokens may remain valid until expiry/revocation; test session and refresh behavior independently. Never publish the secret.

## Rotation acceptance sheet
Record owner, app/trust, public cert fingerprint or secret reference (restricted ticket only), expiry, planned time, previous/new version, baseline, both login flows, unaffected tenant, rollback decision, monitoring window, and retirement confirmation. Track these as pending in the [test matrix](test-matrix.md).
