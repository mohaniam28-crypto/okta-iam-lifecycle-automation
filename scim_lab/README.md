# Okta SCIM 2.0 — Identity Lifecycle Automation

**Status:** Functional lab validation completed | 9 December 2026  
**Regression tests:** 13/13 passed | **Live advanced scenarios:** 5/5 completed

A hands-on IAM engineering project demonstrating how Okta provisions identities
into a custom Python/FastAPI application using SCIM 2.0, and how an administrator
validates lifecycle integrity, group membership, reconciliation and recovery.

## Architecture
```mermaid
flowchart LR
    O[Okta] <-->|SCIM HTTPS| T[Cloudflare tunnel]
    T <--> S[FastAPI]
    S <--> D[(SQLite)]
    P[Postman] --> T
```

Okta stores the authoritative lab profile and manages assignment and push rules.
The target persists user/group resources and stable identifiers. The temporary
tunnel makes the loopback service accessible to Okta; it is not a production
deployment. The broader portfolio also includes a separately validated Windows
AD agent/import/delegated-authentication lab; no continuous AD-to-SCIM pipeline
is claimed here.

## What is implemented
- Core and enterprise user attributes; case-insensitive username lookup and uniqueness.
- User creation, retrieval, list/filter/pagination, replacement, supported PATCH
  replacement, soft deactivation and reactivation using the same SCIM ID.
- Group creation, lookup, pagination, membership add/remove/replace, rename and deletion.
- Separate application-assignment and Group Push groups; department-driven JML and rehire.
- Inbound app import into Okta: existing identity match and new account confirmation.
- Bearer authentication, negative tests, duplicate rejection, atomic group PATCH,
  recovery after an intentional origin outage.
- SQLite persistence across service restart.

## Repository layout
```text
scim_lab/
  scim_service/main.py
  scim_service/__init__.py
  test_scim.py
  test_scim_groups.py
  README.md
  docs/
    architecture.md
    test-evidence.md
    security-cleanup.md
    interview-scenarios.md
```
Other project modules may exist at repository root.

## Run locally (Windows PowerShell)
From the repository root; use an isolated lab tenant and synthetic identities.
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install fastapi uvicorn httpx pytest
cd scim_lab
python -m unittest -v test_scim test_scim_groups
python -m pytest -v test_scim.py test_scim_groups.py
```
Generate a new lab bearer credential privately (see [security cleanup](docs/security-cleanup.md)).
Set `SCIM_BEARER_TOKEN` in the server process; minimum 32 characters, use a random
64-character hex secret. `SCIM_DB` defaults to `scim_users.db` in the working
directory. Set `SCIM_PUBLIC_BASE_URL` to the actual HTTPS tunnel URL with
`/scim/v2` appended (no trailing slash). Do not use a historical quick-tunnel URL.
```powershell
python -m uvicorn scim_service.main:app --host 127.0.0.1 --port 8001
```
In another terminal, if cloudflared is installed, start a temporary lab tunnel:
```powershell
cloudflared tunnel --url http://127.0.0.1:8001 --protocol http2
```
Set the new URL in the server environment and restart Uvicorn if necessary.
Confirm local and public `/health` return healthy. This endpoint only confirms
the process responds, not database or connector readiness.

## Okta configuration
1. Add **SCIM 2.0 Test App (Header Auth)** in an isolated trial tenant.
2. Configure the SCIM base URL and header credential; test API credentials.
3. Enable Create Users, Update User Attributes and Deactivate Users. Leave password sync disabled.
4. Map username, email, names and enterprise attributes (employeeNumber, organization, department).
5. Create a separate assignment group and push-only groups. Scope rules to lab users;
   assign/provision users before pushing memberships.
6. Validate via Postman using Bearer Token authorization. For user lookup, use
   query parameter `filter` with value `userName eq "user@corp.example.test"`.
   For group lookup use `displayName eq "SCIM_PUSH_Finance"`.
7. Inspect System Logs, assignments, Group Push and import results as well as target GETs.

## API surface
| Route | Methods |
|---|---|
| /health | GET (no auth; liveness only) |
| /scim/v2/Users | GET, POST |
| /scim/v2/Users/{id} | GET, PUT, PATCH |
| /scim/v2/Groups | GET, POST |
| /scim/v2/Groups/{id} | GET, PUT, PATCH, DELETE |
| /scim/v2/ServiceProviderConfig | GET |

## Results
| Scenario | Status |
|---|---|
| Native Group Push | Pass |
| Group-rule JML / rehire | Pass |
| Import and reconciliation | Pass |
| Isolated automated regression | 13 passed |
| Live outage and recovery | Pass |

See [test evidence](docs/test-evidence.md) for precise evidence and limitations,
[architecture](docs/architecture.md) for flows, and
[interview scenarios](docs/interview-scenarios.md) for practical discussion.

## Scope and limitations
This is an educational, functional integration, not a certified or production
SCIM implementation. User PATCH is limited to supported replace operations;
filtering supports equality on userName or displayName, not arbitrary SCIM
expressions. No user DELETE, Bulk, password sync, full discovery/schema
endpoints, ETags, load/HA validation or formal standards conformance is claimed.
Group-rule timing and inbound matching depend on Okta configuration. Direct
SCIM imports into Okta through an app connector are distinct from Okta's own
Inbound SCIM API. See [security cleanup](docs/security-cleanup.md) before publishing.

## References
- [Okta SCIM 2.0 guide](https://developer.okta.com/docs/api/openapi/okta-scim/guides/scim-20)
- [RFC 7643 — core schema](https://www.rfc-editor.org/rfc/rfc7643)
- [RFC 7644 — protocol](https://www.rfc-editor.org/rfc/rfc7644)
- [Okta Group Push](https://help.okta.com/okta_help.htm?id=ext_Directory_Using_Group_Push&type=oie)
