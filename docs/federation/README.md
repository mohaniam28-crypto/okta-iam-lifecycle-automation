# Okta multi-IdP federation — hands-on lab
**Lab date:** 2026-12-19 | **Target repository:** okta-iam-lifecycle-automation | **Type:** personal lab / POC, not production deployment

This module documents a central Okta Identity Engine organization brokering inbound Microsoft Entra ID federation (OIDC and SAML), alongside AD delegated authentication and native Okta authenticators. The downstream application uses OIDC. External Okta and Keycloak are planned independent tenants, not completed integrations.

## Newer validation report (21 December 2026)

The status table below is a historical snapshot from 19 December. See the [expanded multi-tenancy POC report](multitenancy-pocs/README.md) and [88-case positive/negative test matrix](multitenancy-pocs/test-matrix.csv) for the latest observed results, remaining limitations and scope qualifications.

## Contents
- [Architecture and tenant isolation](architecture.md)
- [OIDC integration and validation](oidc.md)
- [SAML integration, claims and flows](saml.md)
- [Routing, account linking and duplicate email](routing-and-linking.md)
- [REST API and sanitized evidence](evidence.md)
- [AD Agent incident and RCA](ad-agent-rca.md)
- [Test matrix and remaining work](test-matrix.md)
- [Certificate and secret rotation runbooks](rotation.md)
- [Senior Okta IAM interview preparation](interview.md)
- [Documentation references](references.md)

## Results at a glance
| Area | Status |
|---|---|
| Entra OIDC inbound federation, JIT, group assignment, downstream tokens | Verified from supplied API/log evidence and reported Postman success |
| Entra SAML inbound trust, account link, mapped attributes | Verified |
| SAML IdP-initiated and SP-initiated federation | Verified (SP-initiated trace and Dashboard logs; see evidence limitations) |
| AD delegated password + Okta Verify, downstream OAuth tokens | Verified after clock correction |
| FastPass-only authentication while AD agent disconnected | Observed/reported; strict outage correlation not independently established |
| External IdP authentication during controlled AD outage | Pending |
| Independent IdPs with identical email / cross-tenant isolation | Pending |
| Planned certificate and client-secret rollover | Pending; corrective replacements occurred but are not full rotation tests |
| Application-level authorization / tenant isolation end-to-end | Pending |

Status vocabulary: **Verified** = supported by provided logs/API/configuration; **Observed** = reported or partial evidence; **Pending** = not demonstrated; **Planned** = design/procedure only. A successful Dashboard session is not automatically proof of upstream federation. All sample IDs and email addresses are placeholders, all JSON/log excerpts are sanitized or reconstructed, never raw exports.

## Installation into the existing repository
Extract the ZIP outside the repository, review the documents, then copy `docs/federation/` into the existing repository root. Add a link to `docs/federation/README.md` in the project's root README if desired. No code or existing project files are replaced. Repository structure was not inspected; check for path conflicts before copying.

Suggested local review:
```bash
git status --short
git add docs/federation
git diff --cached --stat
git diff --cached
```
Do not publish until the owner approves. No GitHub commit, push or PR was performed.

## Data hygiene
No credentials, real user addresses, tenant IDs, IP addresses, certificate fingerprints, JWTs, assertion bodies, raw HARs or admin screenshots are included. Keep raw evidence in restricted storage. Revoke/rotate any actual secret or API token exposed during the lab; clear Postman exports and browser captures before sharing. The examples use reserved domains and placeholder IDs. Lab-only settings are not a production security baseline.
