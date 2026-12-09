# Security cleanup and safe GitHub publication
**Status:** Checklist and sanitized documentation prepared. Execution on the
Windows lab and tenant remains required. Never send actual tokens to chat.

## 1. Credential inventory and priorities
| Credential or artifact | Action |
|---|---|
| SCIM bearer token (previously shared) | Treat as compromised; rotate now |
| Okta API token (SSWS) | Review use/age/exposure; revoke exposed tokens, replace only where needed |
| OIDC client secrets / access and refresh tokens | Rotate exposed client secrets, revoke compromised grants/tokens as appropriate |
| Salesforce OAuth credentials | Rotate exposed consumer secrets/tokens using Salesforce controls |
| AD user, service account and DSRM passwords | Rotate if exposed; coordinate AD agent service credential changes; do not blindly change service account |
| GitHub credentials / PAT | Revoke exposed PATs; use Git Credential Manager or least-privileged auth |
| Postman environments | Remove shared secret values, use local secret/Vault storage; redact exported collections |
| DBs, raw logs, backups, browser captures | Keep private; exclude from Git |

A secret removed from a file may remain in Git history, screenshots, shell
logs, shared Postman environments or cached copies. Revocation/rotation is
the first action, not merely adding an ignore rule.

## 2. Rotate the SCIM bearer credential in the lab
Use a short maintenance window: the existing connector may fail briefly.
Preserve the existing database/tunnel URL; do not delete users or groups.
Stop only Uvicorn in its original terminal (Ctrl+C). In that **same** PowerShell
session from scim_lab, generate a cryptographically random credential:
```powershell
$oldScimToken = $env:SCIM_BEARER_TOKEN
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
$env:SCIM_BEARER_TOKEN = -join ($bytes | ForEach-Object { $_.ToString('x2') })
[Array]::Clear($bytes, 0, $bytes.Length)
$env:SCIM_BEARER_TOKEN.Length
```
Length should be 64; do not print the value. Use a secure private transfer
mechanism to put the new value in Okta and Postman. If using the local clipboard,
disable clipboard history/cloud sync, clear it after pasting, and avoid screen
sharing. The Okta Header Auth field uses the complete Bearer header value
where required by this template; Postman Bearer Token field uses only the token.
Restart the origin with existing DB path and public base URL:
```powershell
python -m uvicorn scim_service.main:app --host 127.0.0.1 --port 8001
```
Update the app's provisioning API credential (not the Okta org API token);
test API credentials and save. Update Postman local auth, GET /Users with new
token -> 200; on a separate request use the old token -> 401, without logging it.
Remove old saved token values. Verify 5 lab records and group state persisted,
then check the Okta Tasks page. The old token should no longer work even if
the tunnel URL remains the same. Document only status codes.

If you restart in another shell, environment variables are process-scoped:
set them securely there, using the same DB path. Avoid user/machine-wide
plaintext environment variables. When finished remove old temporary variables
in any shell where defined:
```powershell
Remove-Variable oldScimToken -ErrorAction SilentlyContinue
```

## 3. Review Okta management credentials
In Security > API > Tokens, identify tokens by name, usage and owner.
For a token that may have been exposed, revoke it promptly. If a critical
automation uses it, coordinate controlled replacement and retest the particular
workflow. Do not revoke active AD agent tokens solely because they appear in
the list. Use least privilege, network restriction where appropriate, and a
scoped OAuth service app for longer-term management automation if supported.
For OIDC/Salesforce use the product-specific secret rotation/revocation
mechanism; changing the SCIM header token does not rotate any of these.

## 4. Local Git exclusion rules
Append/merge the following into your existing root .gitignore (do not replace
existing rules). Review tracked examples so harmless config templates remain.
```gitignore
.env
.env.*
!.env.example
*.db
*.db-*
*.sqlite
*.sqlite3
*.sqlite*
*.bak
*.log
*.pem
*.key
*.pfx
*.p12
*.jks
__pycache__/
.pytest_cache/
.venv/
venv/
private/
raw-evidence/
*.postman_environment.json
```
No live DB, tenant-specific secret, private signing key or raw evidence should be
committed. Examples may contain placeholder values only. The service reads
its credential from the environment and rejects missing/short configuration;
the tests intentionally use fake test-only values.

Run in repository root:
```powershell
git status --short
git ls-files -ci --exclude-standard
git diff --stat
git diff --cached --stat
```
The second command lists files already tracked despite ignore rules.
For an identified sensitive tracked path, remove it from the index while
retaining the local file, e.g. `git rm --cached -- scim_lab/scim_users.db`
(only if that exact path is listed). Do not run indiscriminate cleanup commands.
Review the path list and staged diff locally; never paste secret-bearing diffs.
Use an approved secret scanner, e.g. Gitleaks in redact mode (install separately;
check your version's help first):
```powershell
gitleaks git --redact=100 .
gitleaks dir --redact=100 .
```
Review results privately. Test constants can be allowlisted narrowly after
verification; don't bypass actual findings. If a secret was committed,
rotate/revoke first. Coordinate any history rewrite, backups, and force
push separately; don't rewrite history as a routine step.

## 5. Safe evidence for the portfolio
Use sanitized excerpts from test-evidence.md. Redact tenant URLs, real IPs,
Okta IDs, emails from real users, tokens, account details, cookies and
full JWTs in screenshots. Never rely on masking only one field; inspect
all tabs, URL bars and response payloads. Keep raw captures private.
No raw captures or live credentials are included in the documentation ZIP.

## 6. Publish the documentation
After extracting the documentation overlay and reviewing existing files:
```powershell
git add -- scim_lab/README.md scim_lab/docs/architecture.md scim_lab/docs/test-evidence.md scim_lab/docs/security-cleanup.md scim_lab/docs/interview-scenarios.md
git diff --cached --stat
git status --short
```
Review the staged diff privately and run the secret scan first. If you've
updated the root README or .gitignore, stage those individually after review.
Run unit tests from scim_lab; then from repository root:
```powershell
git commit -m "Document validated SCIM provisioning and lifecycle lab"
git push origin main
```
Only push if origin and branch are correct, credentials have been rotated where
needed, and the audit is clean. Don't publish secrets or unsafe screenshots.

## 7. Closeout acceptance
- [ ] Previous SCIM token rejected (401); replacement accepted (200).
- [ ] Okta test API credentials successful; provisioning tasks healthy.
- [ ] Existing users/groups still present; no accidental changes.
- [ ] Review and rotate other exposed credentials, if any.
- [ ] Git tracked files and history secret scan clear or remediated.
- [ ] README and docs reviewed; sanitized excerpts only.
- [ ] Push reviewed commit to intended repository.
- [ ] Stop temporary tunnel when not demonstrating live; keep data backups private.

## References
- https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository
- https://help.okta.com/oie/en-us/content/Topics/security/api.htm
- https://github.com/gitleaks/gitleaks
