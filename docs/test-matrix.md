# Live acceptance test matrix

| ID | Action | Expected | Evidence |
|---|---|---|---|
| TC01 | Joiner with Sales department | Sales group and group-scoped app assignment | CLI verify |
| TC02 | Activate test identity | Active Okta and active Salesforce Standard User | CLI verify |
| TC03 | Launch Salesforce from Okta | SAML login succeeds | Manual fresh browser |
| TC04 | Open Salesforce My Domain | SP initiated login succeeds | Manual fresh browser |
| TC05 | Move to Engineering | Sales group and assignment absent, Salesforce inactive | CLI verify |
| TC06 | Check Engineering entitlement | Intended group and app automatically assigned | Manual, pending dynamic rule |
| TC07 | Reverse mover | Salesforce active; same User ID | CLI verify + private ID comparison |
| TC08 | Leaver | Okta deprovisioned and Salesforce inactive | CLI verify |
| TC09 | New logins after departure | Okta and Salesforce SSO denied | Manual fresh browser |
| TC10 | Existing app session after departure | Access denied; record behavior/time | Manual pre-existing session |
| TC11 | Read audit events | Relevant lifecycle results | CLI events + private console |
| TC12 | Blank profile negative | Failed task, no unauthorized access | Manual isolated test only |
| TC13 | Duplicate username negative | Assignment failure with useful diagnostics | Manual isolated test only |

Before negative tests use a separate app/group or dedicated isolated tenant; never break the working integration.
Capture redacted evidence and actual pass/fail status. A successful API response is not a proof of downstream state.
