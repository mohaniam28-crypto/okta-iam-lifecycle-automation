# Sanitized evidence and REST verification

These excerpts are reconstructed from the supplied Dec 19 logs and API responses. IDs, user attributes and URLs have been replaced consistently. No raw tokens, cookies, signatures, assertion data, correlation IDs or private evidence are included. Timestamps below are IST unless noted. A provider event plus matching user/application context is stronger than a generic successful sign-in.

## REST API workflow
Use a short-lived OAuth management token with least-privilege grants and admin role, e.g. okta.idps.read for IdP reads and okta.users.read for user reads when required. Validate endpoint-specific scopes and role. In Postman use secret storage, no exported credential environment. SSWS was used in the lab; HTTP 401 E0000011 occurred with an unresolved/incorrect authorization variable and was later resolved. Avoid placing secrets in examples or shell history.

| Method and endpoint | Lab result |
|---|---|
| GET /api/v1/users/{userId} | Active external user, SOCIAL credential provider |
| GET /api/v1/users/{userId}/idps | OIDC link initially present |
| GET /api/v1/idps/{samlIdpId} | Initial AUTO disabled; after save restricted AUTO |
| GET /api/v1/idps/{samlIdpId}/users | Empty initially; then one linked existing user |
| GET /api/v1/idps/{oidcIdpId} | OIDC protocol, configured issuer and JIT |

Example (placeholders must be replaced with local authorized values; never commit a token):
```bash
curl --fail --silent --show-error \
  -H "Authorization: Bearer ${OKTA_MANAGEMENT_TOKEN}" \
  -H "Accept: application/json" \
  "https://${OKTA_ORG}/api/v1/idps/${SAML_IDP_ID}/users"
```

For production collection, paginate with Link headers, respect rate limits, and redact response before persistence. An API response does not disclose the stored client secret. Do not infer the secret from a null client_id in a redacted or restricted view.

### Final SAML policy excerpt (sanitized)
```json
{
  "id": "SAML_IDP_A",
  "name": "LAB_Entra_SAML_IdP",
  "status": "ACTIVE",
  "type": "SAML2",
  "policy": {
    "provisioning": {"action": "DISABLED", "profileMaster": false},
    "accountLink": {
      "action": "AUTO",
      "filter": {
        "groups": {"include": ["TENANT_A_GROUP_ID"]},
        "users": {"exclude": null, "excludeAdmins": true}
      }
    },
    "subject": {
      "userNameTemplate": {"template": "idpuser.subjectNameId"},
      "filter": "",
      "matchType": "USERNAME",
      "matchAttribute": null
    },
    "maxClockSkew": 120000,
    "trustClaims": false
  }
}
```
Before: accountLink.action DISABLED; filter null. After restricted AUTO was persisted, first link appeared.

### SAML linked-user excerpt (sanitized, final)
```json
[
  {
    "id": "OKTA_USER_A",
    "externalId": "alice.partner@partner-a.example.test",
    "profile": {
      "firstName": "Example",
      "lastName": "Partner",
      "subjectNameId": "alice.partner@partner-a.example.test",
      "subjectNameFormat": "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress",
      "email": "alice.partner@partner-a.example.test",
      "authNContextClassRef": "urn:oasis:names:tc:SAML:2.0:ac:classes:Password"
    }
  }
]
```
The initial successful link showed firstName and lastName null; later successful assertion populated them. The stable Okta ID remained unchanged. OIDC link existed for that same individual; this does not demonstrate independent-tenant separation.

### OIDC policy excerpt (sanitized)
```json
{
  "id": "OIDC_IDP_A",
  "type": "OIDC",
  "policy": {
    "provisioning": {
      "action": "AUTO",
      "profileMaster": false,
      "groups": {"action": "ASSIGN", "assignments": ["TENANT_A_GROUP_ID"]}
    },
    "accountLink": {"action": "DISABLED"},
    "subject": {"userNameTemplate": {"template": "idpuser.email"}, "matchType": "USERNAME"},
    "trustClaims": false
  }
}
```

## System Log evidence ledger
| Evidence | Observed event(s) | Interpretation |
|---|---|---|
| E01 Dec 18/19 OIDC failure | user.authentication.auth_via_social FAILURE, Microsoft token endpoint 401 | Upstream token exchange failed |
| E02 Dec 19 20:17:33–42 | social login SUCCESS, sign-on CHALLENGE, MFA success, authorization code, ID/access token grants, SSO SUCCESS | Entra OIDC plus local policy completed |
| E03 21:00:06–18; 21:28:15–27 | CHALLENGE, Okta Verify MFA, session, app SSO | FastPass path observed; no AD event in excerpts |
| E04 21:57:16 | user.session.start FAILURE INVALID_CREDENTIALS, Password | Password attempt failed; exact cause not isolated |
| E05 22:00:40–59 | CHALLENGE, AD agent and user delegated auth SUCCESS, password, Okta Verify, grants and SSO success | AD password and MFA after recovery |
| E06 22:38:27 | unable to validate incoming SAML assertion | Trust/configuration failure |
| E07 22:43–23:13 | unknown profile attribute, user not found, unable to match transformed username | Identity-link/attribute issues; native fallback possible |
| E08 23:30:16–19 | attribute warning then SAML IdP SUCCESS | Link established; API proves existing user linked |
| E09 23:34:37–38 | attribute warning then SAML IdP SUCCESS | Mapped first/last names in API |
| E10 23:42:10–27 | warning, SAML IdP SUCCESS, CHALLENGE, MFA, Dashboard code/grants/SSO | SP-initiated route and local session |
| E11 Agent log (Pacific clock) | HTTP 400 invalid_dpop_proof: DPoP proof JWT issued in future | Agent cannot acquire token |
| E12 After NTP and restart | 1 of 1 agent connected | Agent recovery |

Representative System Log filters (use separate clauses and adjust time bounds):
```text
eventType eq "user.authentication.auth_via_IDP"
eventType eq "user.authentication.auth_via_social"
eventType eq "policy.evaluate_sign_on"
eventType eq "user.session.start"
eventType eq "user.authentication.sso"
```
Correlate by transaction/root session/user target plus time; inspect AD agent events by display message or actual eventType from the live log. Avoid treating an unrelated successful login as upstream proof.

## SP-initiated HAR summary
Prior analysis of the supplied browser trace identified an outbound Entra SAML GET with signed AuthnRequest, and later POST to Okta ACS with SAML Success and matching InResponseTo. RelayState was present on both legs but exact equality was not established; no cryptographic verification performed independently. Raw HAR not included or re-read for this package. Logs prove successful inbound SAML and local Dashboard login, not downstream business application access, nor tenant-specific authorization.

## Evidence retention
Store originals privately, redact tokens, cookies, authorization codes, SAMLResponse/SAMLRequest, user identifiers, network addresses, tenant IDs, fingerprints and correlation IDs before review. Share only the minimum excerpts. Capture exact request IDs only in private incident ticket.
