# Machine-to-machine OAuth 2.0 — Client Credentials

A separate read-only service identity lab. The resource server reuses the JWT
validator in the existing `authorization/main.py` (commit 91ec18a or later).
It uses a separate process and a dedicated client allowlist; no modifications to
existing authorization, SCIM, Web, SPA or Native code are necessary.

## Okta setup

1. Applications > Applications > Create App Integration > API Services
   (the exact navigation label may vary). Name it IAM_Workflows_OAuth_API.
2. Configure Client Credentials only and client secret authentication
   (client_secret_basic). Keep DPoP disabled for this simple bearer-token lab.
   Do not assign user groups, enable interactive grants, or grant Okta admin roles.
3. Under Security > API > Authorization Servers > default > Scopes, create
   automation.status, automation.read and automation.write if absent.
   Do not mark them as default scopes. No user consent is needed for this service.
4. Under Access Policies, add IAM_API_Service_Access_Policy assigned only to the
   API service client. Add API_Service_Read_Rule; allow Client Credentials,
   no user (where the UI shows that criterion), and only automation.status and
   automation.read. Do not grant automation.write. Use a short token lifetime,
   e.g. 15 minutes if permitted by the tenant. Leave other policies unchanged.
5. Copy client ID. Keep the generated client secret private; enter it only at
   the hidden Python prompt. No browser login, redirect URI or PKCE is used.
   This is a custom API under /oauth2/default, not the Okta management API.

## Run from the existing repository root

Extract the ZIP so oauth_m2m is alongside authorization and oauth_native.
The existing virtual environment already has the dependencies from
authorization/requirements.txt.

    .\.venv\Scripts\python.exe -m unittest -v oauth_m2m.test_m2m

18 offline tests are expected. They use a locally generated RSA key, signed
test JWTs, mocked JWKS retrieval, local FastAPI requests and mocked OAuth calls.
No real client credentials are required.

## Start service resource API in a separate PowerShell window

    $env:OKTA_ISSUER = "https://trial-4765061.okta.com/oauth2/default"
    $env:OKTA_AUDIENCE = "api://default"
    $env:OKTA_M2M_CLIENT_ID = Read-Host "API Service Client ID"
    $env:OKTA_ALLOWED_CLIENT_IDS = $env:OKTA_M2M_CLIENT_ID
    .\.venv\Scripts\python.exe -m uvicorn oauth_m2m.api:app --host 127.0.0.1 --port 8003

Do not add the service ID to the human-user API's allowlist on port 8002.

## Live client, second PowerShell window

    Invoke-RestMethod http://127.0.0.1:8003/health
    $env:OKTA_ISSUER = "https://trial-4765061.okta.com/oauth2/default"
    $env:OKTA_M2M_CLIENT_ID = Read-Host "API Service Client ID"
    $env:OKTA_M2M_SCOPES = "automation.status automation.read"
    .\.venv\Scripts\python.exe -m oauth_m2m

Paste the secret only at the hidden prompt; never paste it into chat or save it
in a command, file or screenshot. Clear clipboard after use. The client prints
HTTP statuses only and keeps the token in memory.

Expected: GET status 200, GET jobs 200, POST jobs 403.
The POST is a dry run and never changes a resource, even if authorization succeeds.

Negative test 1 (valid token with less privilege):

    $env:OKTA_M2M_SCOPES = "automation.status"
    .\.venv\Scripts\python.exe -m oauth_m2m

Expected: GET status 200, GET jobs 403, POST jobs 403.

Negative test 2 (scope not granted at issuer):

    $env:OKTA_M2M_SCOPES = "automation.write"
    .\.venv\Scripts\python.exe -m oauth_m2m

Expected: token request rejected (normally HTTP 400 or 403 depending on issuer
policy/error). No API calls should follow. Do not broaden the access rule.

Negative test 3 (no bearer token):

    curl.exe -i http://127.0.0.1:8003/api/service/jobs

Expected: 401 Unauthorized.

## Security model and limitations

The same issuer and audience are reused for this training lab, but service and
user APIs run with distinct client allowlists. Service routes also require the
exact configured service client ID and no user-bound uid claim. Grant policy
is Client Credentials only. Scope enforcement happens at the API, not only at
token issuance. The API verifies issuer, audience, RS256 signature, time and
client-ID constraints through the existing validator. For real independent API
products, use distinct audiences/authorization servers where appropriate.

This is a demo, not an OAuth SDK or production workload identity system.
A real workload should use managed secret storage, rotation and preferably
asymmetric client authentication where appropriate. The app does not revoke
tokens on exit. The separate process does not modify the human API permissions.
If a live request is rejected, inspect the Okta System Log and check app grant,
authentication method, custom authorization server policy and scopes.
If user-bound custom claims cause token issuance problems, review their scope
conditions; do not remove existing human-user authorization controls.

## References

- https://developer.okta.com/docs/guides/implement-grant-type/clientcreds/main/
- https://developer.okta.com/docs/concepts/auth-servers/
- https://developer.okta.com/docs/api/openapi/okta-oauth/guides/overview
