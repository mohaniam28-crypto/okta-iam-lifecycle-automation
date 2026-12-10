# Okta IAM authorization lab
Resource API with signed JWT validation, RBAC, ABAC and scopes.
This is a drop-in update to the existing authorization module; existing
endpoint paths and access rules are preserved.

## Policy matrix
| Resource | Valid access token | Group | Scope | Attributes |
|---|---|---|---|---|
| /health | No | — | — | — |
| /api/profile | Yes | — | — | — |
| /api/finance | Yes | LAB_Finance | finance.read | — |
| /api/engineering | Yes | LAB_Engineering | engineering.read | — |
| /api/finance/sensitive | Yes | LAB_Finance | finance.read | department=Finance AND job_title=Senior Financial Analyst |

Use an Okta custom authorization server. JWT validation pins RS256, issuer,
audience and an explicit client ID allowlist; requires expiry, issued-at,
subject, scopes and client ID; validates signature via trusted JWKS and checks
not-before when supplied. Malformed claims fail closed. An ID token is not
accepted as an API access token. JWKS fetch failures return 503; invalid
credentials 401; authenticated users missing entitlement receive 403.
The health endpoint only checks process liveness.

## Install/update safely
Extract into a temporary directory. Back up your original authorization/main.py
outside the repo and merge the following files:
- authorization/main.py
- authorization/test_authorization.py
- authorization/README.md
- authorization/requirements.txt

Keep all existing SCIM files, database, tunnel and root README untouched.
From the repository root in PowerShell:
```powershell
.\.venv\Scripts\python.exe -m unittest -v authorization.test_authorization
.\.venv\Scripts\python.exe -m pytest -v authorization/test_authorization.py
```
Existing dependencies should be sufficient. If needed, use
`.\.venv\Scripts\python.exe -m pip install -r authorization/requirements.txt`.
The module does not require requests.

## Configure live API (separate terminal, from repository root)
```powershell
$env:OKTA_ISSUER = Read-Host "Custom authorization server issuer URL"
$env:OKTA_AUDIENCE = "api://default"
$env:OKTA_ALLOWED_CLIENT_IDS = Read-Host "Allowed web client ID (comma-separated if testing multiple clients)"
.\.venv\Scripts\python.exe -m uvicorn authorization.main:app --host 127.0.0.1 --port 8002
```
Issuer must be the custom authorization server URL, e.g.
https://your-okta-domain.example.test/oauth2/default (no /v1/token).
Audience must exactly match the server configuration. The client ID is the
OIDC app identifier from the app's General settings, not the client secret.
Only explicitly approved client IDs are accepted. No secrets need to be saved
to source or displayed. Do not change the running SCIM service on port 8001.

## Okta settings to review
In Security > API > Authorization Servers, open the existing custom server.
Verify audience and access policy/rule for the assigned test client and grant.
Ensure the following custom scopes exist and are permitted where appropriate:
finance.read and engineering.read. Verify access-token claims, not ID-token
claims: groups (filter to lab groups), department, job_title, employee_number.
Keep existing rules; do not loosen authentication controls to make tests pass.
For the sensitive Finance route, use an approved lab identity having exactly
LAB_Finance, department Finance and title Senior Financial Analyst.
Existing lab identities/groups can be reused after checking assignments.

## Live validation in Postman
Use the existing OIDC Web or SPA app configuration and obtain a fresh access
token with the relevant scope(s). In Postman use Authorization > Bearer Token
and the access token privately (not ID token). Do not share raw JWTs or client
secrets. Request local API paths via http://127.0.0.1:8002.

| ID | Scenario | Expected |
|---|---|---|
| L01 | GET /health | 200 |
| L02 | GET /api/profile with real access token | 200, inspect groups/attributes/scopes locally |
| L03 | Finance user with finance.read | /api/finance 200 |
| L04 | Same user with correct title and department | /api/finance/sensitive 200 |
| L05 | Missing token | 401 |
| L06 | Corrupt signature or malformed token | 401 |
| L07 | Real ID token substituted for access token | 401 |
| L08 | Finance user with openid/profile but no finance.read | /api/finance 403 |
| L09 | Finance user with no Engineering group, engineering.read if issued | /api/engineering 403 |
| L10 | Finance group + scope but title/department does not satisfy sensitive rule | /api/finance/sensitive 403 |
| L11 | Move an isolated test user to Engineering; obtain fresh access token | /api/engineering 200; /api/finance 403 |

If Okta refuses to issue a requested scope, that is an authorization-server
policy denial; it is not evidence of a 403 returned by the API.
Use an isolated lab user for profile/group changes; restore state if required.
Old unexpired JWTs can retain previous group claims until expiry. A fresh
token proves current claim issuance, not revocation of previously issued
tokens. Immediate revocation requires a separate strategy such as
introspection or another appropriate revocation mechanism.

## Offline automated test evidence
32 unittest cases passed locally during package preparation. They create
ephemeral RSA keypairs and sign real JWTs, mock only remote JWKS retrieval,
and drive FastAPI endpoints using TestClient. Includes wrong signature, issuer,
audience, client ID, expired token, future timestamps, malformed claims, group
scope and ABAC denials, both allowed groups, mover fresh-token behavior,
unknown signing key and JWKS outage. These are not live Okta tests; capture
the live results separately. No private keys or bearer tokens are saved.

## Security boundary
Lab implementation only: no production deployment, no remote introspection,
no distributed session/token revocation, no service-to-service authorization
policy, no performance/HA or formal compliance testing. Keep client secrets
and bearer tokens out of Git, console output, logs and shared screenshots.
Use distinct identities and minimum group/scopes for each live test.
Run Gitleaks redacted scan before committing new files.

## Official references
- https://developer.okta.com/docs/guides/validate-access-tokens/-/main/
- https://developer.okta.com/docs/concepts/auth-servers/
- https://developer.okta.com/docs/concepts/api-access-management/

## Architecture and test evidence
- [Architecture](docs/architecture.md)
- [Live and automated test evidence](docs/test-evidence.md)
- [Security closure and interview preparation](docs/security-and-interview.md)

Windows test run: 32 passed, 15 subtests passed. Live test report records
11/12 planned scenarios passed (9 screenshot-supported and 2 operator-confirmed);
the independent department-only ABAC case is automated-only. AD group cleanup
was verified locally; post-cleanup import is a remaining check.
