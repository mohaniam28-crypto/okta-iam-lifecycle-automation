# Native OAuth with PKCE — Test Evidence

**Lab date:** 10 December 2026  
**Environment:** Windows, Python 3.14 virtual environment, Okta custom authorization server, local FastAPI API  
**Module:** `oauth_native`  
**Status:** Live validation passed; security scan and Git publication pending.

## Architecture

The native public client launches the system browser for OAuth Authorization Code with
PKCE (S256). It generates a random state and verifier, receives the authorization
code on `http://127.0.0.1:8765/callback`, validates state, exchanges the code at the
token endpoint and calls the API at `http://127.0.0.1:8002` with a bearer access token.
The API validates the JWT and checks group membership, scopes and (on the sensitive
finance route) user attributes. No client secret is used by the native client.

## Configured lab

- Native app: `IAM_Workflows_OAuth_NativeMy Native App` (visible name in supplied screenshot).
- Authorization policy: `IAM_Native_Access_Policy`, active, assigned to the native app.
- Rule: `Native_Engineering_Access_Rule`, active with four configured scopes.
- Expected user: Alice, Engineering identity, assigned through LAB_Engineering.
- Positive request scopes: `openid profile email engineering.read`.
- Negative request scopes: `openid profile email`.

## Automated offline regression

User-provided Windows terminal output: 12 tests passed in 0.008 seconds.
These tests use local logic and mocks, not live Okta.

| Test | Result |
|---|---|
| API bearer header | PASS |
| Authorization request parameters | PASS |
| Callback denial handling | PASS |
| Duplicate or missing callback parameters | PASS |
| Valid callback | PASS |
| Wrong callback path | PASS |
| Wrong state | PASS |
| Redirect blocking | PASS |
| Insecure issuer rejection | PASS |
| RFC PKCE challenge vector | PASS |
| Token exchange request | PASS |
| Invalid token response rejection | PASS |

Command: `python -m unittest -v oauth_native.test_native`

## Live validation

Both browser callbacks displayed the application's success message. The supplied
Uvicorn logs verify the following actual HTTP statuses. No authorization codes,
state values, tokens or callback query strings are retained in this report.

| ID | Scenario | Endpoint | Expected | Actual | Result |
|---|---|---|---|---|---|
| N-01 | API availability | /health | 200 | 200 | PASS |
| N-02 | Positive scope | /api/profile | 200 | 200 | PASS |
| N-03 | Positive scope | /api/engineering | 200 | 200 | PASS |
| N-04 | Positive scope | /api/finance | 403 | 403 | PASS |
| N-05 | Positive scope | /api/finance/sensitive | 403 | 403 | PASS |
| N-06 | Missing engineering.read | /api/profile | 200 | 200 | PASS |
| N-07 | Missing engineering.read | /api/engineering | 403 | 403 | PASS |
| N-08 | Missing engineering.read | /api/finance | 403 | 403 | PASS |
| N-09 | Missing engineering.read | /api/finance/sensitive | 403 | 403 | PASS |

Evidence basis: user-provided terminal logs and callback screenshots in the lab
conversation. The status codes establish the access decisions; the exact denial
response bodies and token claims for these native runs were not supplied. The
sensitive-finance denial is not an isolated test of the ABAC condition; that is
covered separately in the authorization module.

## Security and limitations

- State validation, PKCE and token exchange request construction have automated coverage.
- The client retains the access token in process memory and does not intentionally
  log the token or persist it.
- Do not publish the raw browser screenshots: callback query strings contain
  authorization codes and state.
- This is a native CLI learning lab, not a production-ready OAuth SDK.
- The native client does not validate ID tokens or use ID tokens to establish a
  local authenticated session; resource authorization is enforced by the API.
- Refresh and token revocation, explicit MFA methods, live wrong-verifier tests,
  and DPoP are outside the validated scope.
- Git staging, secret scanning, publication and CI verification remain pending
  until confirmed from the repository.
