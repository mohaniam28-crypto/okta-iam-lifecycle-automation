# Native OAuth client — Okta + existing authorization API

This interactive command-line lab uses a system browser, OAuth authorization code with
PKCE S256, random state and an HTTP loopback redirect. It sends the access token to the
existing local FastAPI API, which is responsible for validating the JWT and enforcing
RBAC/ABAC/scopes. It does not use the ID token for authentication, need a client secret,
store tokens on disk or print the access token. This is a training client, not a
production desktop app or a replacement for an OAuth SDK.

## 1. Configure Okta

Create a separate OIDC **Native Application** in Applications > Applications.
Suggested label: IAM_Workflows_OAuth_Native. Enable Authorization Code, no client
secret (public client / None), and PKCE. Register exactly:

    http://127.0.0.1:8765/callback

Assign the application to LAB_Engineering (the current lab user Alice must be
assigned). Keep the original web app unchanged. Under Security > API > Authorization
Servers > default, ensure the relevant access policy/rule includes the new native
client, the Authorization Code grant and the engineering.read scope for the intended
user. Do not broaden finance access to make a test pass. Copy the public native Client ID.

## 2. Extract into the repository root

The folder oauth_native must be alongside authorization and scim_lab.
From the repository root, run:

    .\.venv\Scripts\python.exe -m unittest -v oauth_native.test_native

Expected: 12 tests pass. No additional packages needed by the native client.

## 3. Restart the existing API

Stop only the existing authorization Uvicorn process with Ctrl+C in its terminal.
From the repository root in that terminal:

    $nativeId = Read-Host "Native app Client ID"
    $env:OKTA_ISSUER = "https://trial-4765061.okta.com/oauth2/default"
    $env:OKTA_AUDIENCE = "api://default"
    $env:OKTA_ALLOWED_CLIENT_IDS = "0oa1afskjhrRLLZZE698,$nativeId"
    .\.venv\Scripts\python.exe -m uvicorn authorization.main:app --host 127.0.0.1 --port 8002

Both the existing web client and the new native client are allowed by the API.
Adjust the issuer and existing client ID only if your actual lab values differ.

## 4. Launch native client

Open a second PowerShell window at repository root.

    $env:OKTA_ISSUER = "https://trial-4765061.okta.com/oauth2/default"
    $env:OKTA_NATIVE_CLIENT_ID = Read-Host "Native app Client ID"
    $env:OKTA_NATIVE_SCOPES = "openid profile email engineering.read"
    .\.venv\Scripts\python.exe -m oauth_native

Sign in as Alice in the browser. The browser redirects to localhost; return to
PowerShell. The client obtains a fresh access token and calls four local endpoints.

| Endpoint | Expected with Alice's current Engineering identity |
| --- | --- |
| GET /api/profile | 200; LAB_Engineering, Engineering, Software Engineer, engineering.read |
| GET /api/engineering | 200 |
| GET /api/finance | 403 |
| GET /api/finance/sensitive | 403 |

The CLI prints actual results; a 403 can be an expected denial. Compare the
results against this table rather than relying on the process exit code.

For a scope-denial test, set OKTA_NATIVE_SCOPES to "openid profile email" and
launch again. Profile should be 200; Engineering should be 403, insufficient
scope. The exact claims depend on your Okta policy and current user.

## 5. Troubleshooting

- Redirect mismatch: exact registered URI, including IP, port and /callback.
- Access denied or invalid scope: check user assignment, rule and scope configuration.
- API 401: confirm the issuer, audience and allowed client IDs in the API process.
- Port occupied: close any previous native client on port 8765.
- Browser callback timeout: verify the browser completed sign-in, and keep the
  terminal running; retry after fixing the issue.
- No token exchange: the native client must use Authorization Code with PKCE and
  public-client authentication (no secret).

## 6. Evidence and cleanup

Capture only terminal results and sanitized screenshots, never tokens, codes,
PKCE verifiers, browser callback URLs, or credentials. The 12 offline regression
tests are not a substitute for the live Okta login. Complete live evidence and
run Gitleaks before staging/publishing. The client keeps tokens only in memory;
exiting does not revoke an issued token. Revoke exposed tokens separately.
