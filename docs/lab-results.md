# Manual lab evidence — 2026-12-06

Evidence comes from the operator's screenshots, uploaded log analysis and reported browser behavior
during the interactive lab. No raw screenshots, identity identifiers, or token-bearing log exports are
included here. These are manual results, distinct from automated offline test results.

| Scenario | Result | Observation |
|---|---|---|
| SAML IdP initiated | Pass | Operator reported successful login |
| SAML SP initiated | Pass | Operator reported successful login |
| OAuth connector | Pass | Provisioning settings became available |
| Group rule | Pass | Sales membership added after department update |
| Joiner | Pass | New test user appeared active with Standard User; SSO observed |
| Mover | Partial | Salesforce assignment removed, account inactive, new login denied; Engineering membership manual |
| Reverse mover | Pass | Salesforce account active and application access restored; ID continuity not independently verified |
| Leaver | Pass | Okta deactivated, external account deactivated, new login denied |
| Existing session | Pass (reported) | Operator reported existing Salesforce browser session was logged out |
| System Log | Pass | Success for deactivation and downstream deprovisioning |
| Duplicate username | Open | Separate assignment error, resolution not recorded |

Active Salesforce user count reported: 6/10 before mover, 5/10 after, 6/10 after reverse mover,
5/10 after leaver. Observed Leaver log timestamps were approximately two seconds apart between
Okta deactivation and downstream deprovisioning, not a production SLA.

## Scope
No custom workflow was required for core JML. A dedicated SCIM endpoint, fully automated
Engineering assignments, live API test execution, and advanced workflows remain follow-ups.
