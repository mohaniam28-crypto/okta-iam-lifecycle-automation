# Machine-to-Machine OAuth 2.0 — Test Evidence

**Lab date:** 10 December 2026  
**Module:** oauth_m2m  
**Environment:** Windows, Python virtual environment, Okta custom authorization server and local FastAPI resource API  
**Status:** 18/18 offline tests passed; live Okta token issuance blocked by tenant entitlement. No live resource API authorization result is claimed.

## Configuration and architecture

- Okta application: IAM_Workflows_API_Service; application type Service; Client Credentials enabled at the application level.
- Custom authorization server: default.
- Requested scopes: automation.status and automation.read.
- Restricted scope for negative testing: automation.write.
- Separate machine-only API on port 8003, with a dedicated service client allowlist; the human-user API on port 8002 remains separate.
- The client uses HTTP Basic client authentication at the token endpoint and bearer tokens at the local API. It prompts for the client secret without displaying it.
- The authorization server's Add Rule dialog did not offer Client Credentials, including after expanding Advanced. No substitute grant or broad policy was enabled.

## Automated regression results

User-provided Windows terminal output: 18 tests ran in 0.196 seconds; OK.
The development environment also passed all 18 offline tests.

| Test | Result |
|---|---|
| API authorization header | PASS |
| Invalid token response rejection | PASS |
| HTTPS issuer requirement | PASS |
| Redirect prevention | PASS |
| Client Credentials request construction | PASS |
| Expired token | PASS |
| API health | PASS |
| Human token rejected even when allowlisted | PASS |
| Missing read scope | PASS |
| No token | PASS |
| Read permitted | PASS |
| Status permitted | PASS |
| Untrusted client | PASS |
| User-bound token rejected | PASS |
| Write denied | PASS |
| Write-scope dry run | PASS |
| Wrong audience | PASS |
| Wrong issuer | PASS |

Command: `python -m unittest -v oauth_m2m.test_m2m`

The tests use locally generated RSA signing keys, mock remote JWKS retrieval,
verify signed JWTs using the real validator and exercise FastAPI endpoints
locally. OAuth request/response tests mock the token endpoint. They do not
prove that Okta issued a live access token.

## Live Okta attempt

The service client was executed twice from Windows. Both attempts returned
`Token request rejected (HTTP 400)`.

Okta System Log supplied by the lab operator:

| Time (local, Dec 10) | Event | Outcome |
|---|---|---|
| 12:51:28 | OAuth2 token request | FAILURE |
| 12:51:38 | OAuth2 token request | FAILURE |
| 12:52:18 | OAuth2 token request | FAILURE |
| 12:52:31 | OAuth2 token request | FAILURE |

All four events reported the same reason:

`invalid_grant_type_or_token_exchange_sku_not_enabled`

The application-level grant was present, but the authorization server's rule
editor did not permit configuring the grant. In combination with the vendor's
documented NHI Authentication Token entitlement requirement, this is consistent
with an entitlement restriction preventing live custom authorization server
Client Credentials validation in this tenant.

No access token was obtained; requests to the protected resource API were not
performed with a real Okta service token. No production, licensed-tenant,
end-to-end or DPoP validation is claimed.

## Planned follow-up

- Validate actual Client Credentials issuance and scope enforcement with a
  suitable licensed Okta tenant or a separately configured Keycloak lab.
- Keep identity provider-specific token formats and validation rules separate.
- Run secret scanning and publish this evidence and implementation after review.
- Do not commit secrets, raw access tokens, screenshots containing credentials,
  or private keys.

## Vendor references

- Okta Help, Create access policies:
  https://help.okta.com/en-us/content/topics/security/api-config-access-policies.htm
- Okta Support, grant type must be authorized on the application and policy:
  https://support.okta.com/help/s/article/the-client-is-not-authorized-to-use-the-provided-grant-type?language=en_US
- Okta Developer, Client Credentials:
  https://developer.okta.com/docs/guides/implement-grant-type/clientcreds/main/
