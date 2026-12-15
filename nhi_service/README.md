# Okta service identity: private_key_jwt, DPoP and scoped RBAC

## Purpose
A read-only machine-to-machine portfolio lab using a live Okta trial. It is separate from the existing custom authorization server OAuth M2M exercise; success here does not resolve any custom-server licensing limitation.

## Architecture
```mermaid
sequenceDiagram
  participant P as Python service
  participant O as Okta org authorization server
  participant A as Okta Management API
  P->>O: Client credentials + signed JWT + DPoP proof
  O-->>P: 400 nonce challenge
  P->>O: New assertions and proof with nonce
  O-->>P: DPoP-bound token
  P->>A: GET users + token + per-request proof
  A-->>P: 200 scoped result or 403 outside scope
```

## Setup
1. Create an API Services application using an Okta-generated client ID.
2. Set public/private key authentication. Generate the RSA signing key locally (or use the existing lab key); register only the public JWK.
3. Enable DPoP and client credentials. Grant only `okta.users.read`.
4. Assign a custom role containing View users and their details, scoped to a resource set containing precisely one test user. Independently confirm a second test user exists outside the resource set. Do not grant Super Admin or write access.
5. Use the org authorization server endpoint `/oauth2/v1/token`, not the custom `/oauth2/default/v1/token`.

## Run locally (WSL)
From the repository root:
```bash
cd nhi_service
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Only for a NEW key; do not overwrite the existing lab key:
python validate.py generate-keys --directory ~/.okta-nhi
# Configure values for your own test org; do not commit them:
export OKTA_DOMAIN='https://YOUR-ORG.okta.com'
export OKTA_CLIENT_ID='YOUR_CLIENT_ID'
export OKTA_KEY_ID='lab-nhi-key-001'
export OKTA_PRIVATE_KEY="$HOME/.okta-nhi/private_key.pem"
export OKTA_IN_SCOPE_USER_ID='YOUR_IN_SCOPE_USER_ID'
export OKTA_OUT_OF_SCOPE_USER_ID='YOUR_OUT_OF_SCOPE_USER_ID'
python validate.py run
```
The consolidated runner is adapted from the interactive lab scripts. It uses a separate ephemeral RSA DPoP key, fresh JWT IDs, a nonce retry, and token hashing for the API proof. It fails on unexpected statuses and does not intentionally print access tokens, private keys or user IDs. The runner expects exactly one visible test user (single page). It performs token POSTs, read-only GETs, and negative token requests, not user modifications. Use a dedicated authorized test tenant. For production, replace the unencrypted local signing file with a managed signing service and implement key rotation, token lifecycle, rate-limit handling and monitoring.

## Sanitized live evidence (15 Dec 2026)
These are results reported from the original interactive scripts and System Log, not a claim that this refactored runner has been re-executed against the tenant.

| Check | Observed |
|---|---|
| RSA signing / client authentication | Token accepted |
| DPoP nonce challenge | 400 then 200 |
| Token issuance | DPoP, 3600 seconds, okta.users.read |
| User listing | 200, exactly one visible user |
| In-scope user by ID | 200 |
| Out-of-scope user by ID | 403 E0000006 |
| Missing proof | 400 |
| Ungranted write scope | 400 consent_required |
| Expired assertion | 401 invalid_client (expired) |
| Invalid signature | 401 invalid_client (signature invalid) |
| System Log | Token request CHALLENGE, access token SUCCESS, scope FAILURE no_org_scopes_granted |

The initial user retrieval by URL-encoded email returned HTTP 400; list and direct user ID requests worked. Exact cause not independently confirmed. The expired and invalid-signature cases were confirmed through HTTP responses; the supplied System Log snapshot showed nonce challenges, grants and the scope failure, not those two individual failures.

Audit manually under Reports > System Log, filtered to the application, and correlate token events and outcomes. Do not publish raw CSV, IDs, IPs or tokens. Revoking/rotating credentials, wrong-key DPoP, workload federation, and delegated agent authorization are follow-up labs, not claimed as tested here.

## References
- https://developer.okta.com/docs/guides/implement-oauth-for-okta-serviceapp/
- https://developer.okta.com/docs/guides/dpop/oktaresourceserver/main/
- https://developer.okta.com/docs/api/openapi/okta-management/management/tags/user
