# Enterprise IAM lifecycle automation — Okta + Salesforce

A hands-on lab demonstrating SAML federation, OAuth-backed native Salesforce provisioning,
attribute-driven group access, lifecycle operations, verification, and incident RCA.
This is a personal lab, not a claim of production deployment.

## Architecture

```mermaid
flowchart TD
  A["CLI / HR identity event"] --> B["Okta Universal Directory"]
  B --> C["Department group rule"]
  C --> D["Salesforce_Sales"]
  D --> E["App assignment + ProfileId"]
  E --> F["Salesforce native API"]
  F --> G["Account active / inactive"]
  B --> H["System Log"]
  G --> I["Read-only verification"]
  H --> I
```

SAML handles sign-in separately from the provisioning connector. This project does not
claim SCIM support, nor does it implement a SAML service provider. The automation drives
Okta management APIs; the configured Okta connector continues to own Salesforce writes.

## Lab results (6 December 2026)

- SAML IdP- and SP-initiated login validated.
- OAuth connection to native Salesforce provisioning validated.
- Sales group rule, account creation, unassignment, deactivation and reverse-mover reactivation observed.
- Leaver login denial and termination of the tested existing Salesforce browser session reported.
- Root cause resolved: blank Salesforce profile; mapped Standard User.
- Engineering membership was manually managed during Mover testing; fully dynamic Engineering
  assignment is a separate follow-up.
- Duplicate username is a separate negative case; remediation not confirmed.
- Live REST API Joiner, Mover and Okta Leaver exercised using Python/PowerShell.
  Full guarded Sales baseline → Mover → Reverse Mover → Leaver passed in the live lab,
  including independent downstream access state and same Salesforce User ID checks.
  See [live API evidence](docs/live-api-results.md).
  See [manual lab report](docs/lab-results.md) for the earlier manual run.

## Run offline tests

Requires Python 3.11+; no runtime dependencies.
```sh
python -m unittest discover -s tests -v
```
Tests are also discoverable by pytest if installed. CI runs only offline tests, not live changes.

## Live lab prerequisites

1. Separate non-production Okta tenant and dedicated disposable test identity.
2. Working Salesforce SAML and OAuth provisioning, with Create, Update, Deactivate enabled.
3. Active Sales rule: `user.department == "Sales"`; Salesforce app assigned to that group.
   Configure the app group Profile URL (Standard User in this lab), and check spare licenses.
   Separate admin assignments from ordinary access groups before changing group attributes.
4. Provide Okta organization origin, application ID and group ID. Obtain an org authorization
   server access token with appropriate admin roles and permissions. Read scopes:
   `okta.users.read`, `okta.groups.read`, `okta.apps.read`, `okta.logs.read`.
   Writes need `okta.users.manage` and relevant admin permissions. Prefer scoped OAuth;
   an SSWS token is a lab-only alternative with inherited admin permissions.
5. For independent Salesforce verification, obtain a separate appropriately scoped,
   authorized Salesforce API access token and instance URL. Do not reuse the Okta connector secret.
6. Set variables shown in `.env.example` in your shell. The CLI does not load .env files.
   Use a secret manager or secure prompt, never paste tokens into chat or shell history.
   Keep evidence local; the project ignores evidence, raw CSVs and screenshots.

## Test execution

Use a unique Salesforce username and an email address you control.
Set LAB_TEST_LOGIN to that exact lab account. All writes require --apply and that exact match.
Do not use your administrator account.

```sh
# Dry run; no API call
python -m iam join --login lab-test@example.invalid

# Create staged account, then activate via CLI / welcome process.
python -m iam join --login lab-test@example.invalid --email lab-test@example.invalid --apply
# Replace the example placeholders with your authorized real test identity.

# Verify joiner after activation; replace the Salesforce username if mappings differ.
python -m iam verify --login lab-test@example.invalid --sf-username lab-test@example.invalid --expected sales

# Mover
python -m iam move --login lab-test@example.invalid --department Engineering --apply
python -m iam verify --login lab-test@example.invalid --sf-username lab-test@example.invalid --expected engineering

# Reverse mover
python -m iam move --login lab-test@example.invalid --department Sales --apply
python -m iam verify --login lab-test@example.invalid --sf-username lab-test@example.invalid --expected sales

# Leaver (only a disposable identity)
python -m iam leave --login lab-test@example.invalid --apply
python -m iam verify --login lab-test@example.invalid --sf-username lab-test@example.invalid --expected leaver

# Read-only state and selected audit events
python -m iam inspect --login lab-test@example.invalid
python -m iam events --login lab-test@example.invalid --since 2026-12-06T00:00:00Z --until 2026-12-07T00:00:00Z
```

PowerShell uses the same commands (replace environment variables through `$env:NAME`).
Verification polls for asynchronous state changes, returns exit 1 if expectations are not met,
and exit 2 for configuration/API errors. A timeout is not proof of permanent failure.
The verifier checks target account activity and profile, not actual SAML authentication or
browser-session revocation. Test both separately with an isolated browser and record outcomes.
The Engineering check validates only removal of Sales access, not entitlement to Engineering apps.
For reverse-mover identity continuity, compare the original and restored Salesforce User IDs privately.

## Enhanced guarded lifecycle testing

Run in a dedicated lab with an email and Salesforce username you control.
Never use an administrator. Clean up any incorrectly created test identity before testing.

```powershell
# New or existing STAGED dedicated test user (requires matching primary email)
python -m iam activate --login $env:LAB_TEST_LOGIN --apply
# For intentionally reactivating a DEPROVISIONED lab user only:
# python -m iam activate --login $env:LAB_TEST_LOGIN --reactivate --apply
# Complete the activation email/enrollment before continuing.
python -m iam wait --login $env:LAB_TEST_LOGIN --expected sales --timeout 900 --report
```

The wait command checks Okta only, including GROUP scope, assignment status
(PROVISIONED or ACTIVE), SYNCHRONIZED, nonempty external ID and last-sync time.
It does not independently prove a Salesforce account's active flag.

With a separate authorized Salesforce read-only API token and instance URL in
the shell (see .env.example), run independent verification:

```powershell
python -m iam verify --login $env:LAB_TEST_LOGIN --sf-username $env:LAB_TEST_LOGIN --expected sales --timeout 900 --report
# Read-only persistent configuration check (works even after the lab user has left)
python -m iam preflight --login $env:LAB_TEST_LOGIN
# Dry-run: no API calls or changes
python -m iam cycle --login $env:LAB_TEST_LOGIN
# Live cycle: starts with verified active Sales baseline; ends with deactivation
python -m iam cycle --login $env:LAB_TEST_LOGIN --sf-username $env:LAB_TEST_LOGIN --timeout 900 --report --apply
```

Use the real mapped Salesforce username if it differs from Okta login. The
cycle first checks the persistent app-group profile, then the Sales baseline, Mover,
Reverse Mover and Leaver in order. Preflight fails before lifecycle writes if the
app group is missing or the configured profile is blank or unexpected.
This is a configuration check, not proof of provisioning; the independent Salesforce
verification remains required. Set SF_GROUP_PROFILE only when the exact stored
group value differs from SF_EXPECTED_PROFILE (for example a reference ID).
For the observed lab, both are Standard User.
Use IAM_SF_API_VERSION=65.0 for Python to avoid the Salesforce CLI environment
variable conflict. Python accepts either 65.0 or v65.0 and normalizes the REST path;
SF_API_VERSION remains a fallback for existing configurations.
It compares the original Salesforce User ID across all stages and verifies
that Okta links to that same ID when assigned. It stops before the next write
if verification fails. It intentionally ends with a deactivated lab account.
No automatic rollback or reactivation after a failed gate; inspect before retrying.
Timeout is per gate (in-flight bounded API requests may extend wall-clock time).
Reports in ignored evidence/ contain check results and selected audit events,
not credentials or account identifiers. Audit events can arrive late; rerun
events if needed. SSO and live app session termination remain separate checks.
CI continues to execute only offline tests.

## Safety and troubleshooting

- No password sync, admin elevation, user deletion, manual group membership, or direct Salesforce writes.
- Read-only requests use bounded retry and same-origin pagination; writes are not blindly retried.
- Before applying a change, verify the tenant and test user. Deactivation can revoke access to
  *all* apps assigned to that user, not only Salesforce. Restore intentionally through the admin console.
- See [RCA](docs/troubleshooting.md), [manual test matrix](docs/test-matrix.md), and
  [API references](docs/references.md).
