# Security closure and interview preparation

## Before publishing
- Revoke any exposed access token using the issuer's revocation endpoint if not already done; remove it from clipboard and Postman stored tokens. Generate a fresh token for further tests. Do not include live access/ID/refresh tokens, client secrets, SSWS tokens or DB files in Git. An exposed client secret must be rotated; do not assume a client secret was exposed merely because an access token was shared.
- Review environment settings; document placeholders only. The API requires issuer, audience and approved client IDs, not a client secret.
- Ensure the server is bound to localhost and no public tunnel exposes the authorization API.
- Confirm the final AD import after stale group cleanup and verify actual entitlement sources.
- Run pytest, inspect the scoped staged files and scan history plus staged changes using Gitleaks.
- Manually review scan results and staged content; a clean scanner is not proof that every secret or private identifier is absent.

From the Windows repository root:
```powershell
git status --short
.\.venv\Scripts\python.exe -m pytest -v authorization/test_authorization.py
gitleaks git --redact=100 .
gitleaks dir --redact=100 .\authorization
git add -- authorization/__init__.py authorization/main.py authorization/test_authorization.py authorization/requirements.txt authorization/README.md authorization/docs/
git diff --cached --stat
git diff --cached --name-only
gitleaks git --pre-commit --staged --redact=100
```
Only proceed when the scan and manual review are clean and only intended files are staged.
```powershell
git commit -m "Implement and validate Okta JWT RBAC ABAC authorization"
git push origin main
git log -1 --oneline
git status --short
```
Do not stage unrelated SCIM legacy files or environment directories. No credential values are required in commit messages or docs.

## Scenario-based interview preparation

**1. Why did an authenticated user get 403?**
Authentication and JWT validation succeeded; application entitlement failed. Inspect group, scope and required business attributes independently. A Finance user with a junior title retains general Finance access but fails sensitive ABAC.

**2. Why was valid-looking JWT rejected with 401?**
A token can be signed by the provider yet be wrong for the API. Verify issuer, audience, expiry, client allowlist, token type and trusted signing key. Do not disable verification. In the lab, after checking the claims and aligning the allowlist a fresh token succeeded; the original failure's exact cause was not independently isolated.

**3. Why did the title change not affect an older token?**
Signed token claims are a snapshot at issuance. AD import updates the authoritative profile in Okta, not the existing signed JWT. Obtain a fresh token; design short token lifetime and appropriate revocation or introspection for high-risk access. Local JWT validation alone cannot assure instant revocation.

**4. Why can group membership alone be insufficient?**
The route requires both the Finance group and finance.read. A valid token without that scope was denied with 403 even with the correct group. The sensitive route also checks two user attributes.

**5. How did you test a mover?**
Changed department/title in AD, imported to Okta, inspected a fresh OAuth token, and verified Engineering grant and Finance deny. Checked AD security groups independently; found and corrected stale Finance membership. Final AD import and other downstream entitlements remain a separate verification.

**6. Why does an AD-sourced profile lack an edit option?**
The directory owns mapped attributes. Update the authoritative directory, then reconcile/import rather than forcing local profile overrides.

**7. How do you test token security without live dependencies?**
Use ephemeral RSA keypairs, signed JWTs and mocked JWKS retrieval for deterministic positive and negative tests. Then obtain real Okta tokens to validate issuer integration, claims and live decisions.

**8. How do you extend this to service/AI identities?**
Use separate OAuth clients and explicit machine authorization policies with least-privilege scopes, client authentication, short-lived credentials and audit. Do not assume employee group/title claims for client credentials tokens or conflate a service principal with a human identity.

**9. What is the difference between 400, 401, 403, 404 and 503?**
400 can indicate malformed OAuth request/callback; 401 invalid/missing credentials; 403 authenticated but denied by policy; 404 unknown route; 503 unavailable dependency/configuration. Check response detail and logs, not only codes.

**10. How would you prevent privilege accumulation?**
Reconcile both authoritative directory groups and downstream app entitlements against the target role, remove old membership, verify new assignment and test a fresh token. Consider separation of duties, access reviews, approvals, and urgent revocation where required.
