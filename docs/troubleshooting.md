# RCA — automatic assignment blocked by blank Salesforce profile

**Observed error:** App could not be assigned automatically. Blank is an invalid value for profile field (code blank).

**Symptoms:** Group-based assignments had warnings; individual assignments did not.
Group rules added users correctly, but Salesforce access was unavailable.

**Isolation:** Verified authentication, group rule, group-to-application assignment, user inheritance,
and provisioning tasks. The Salesforce app schema exposed `profile`, referencing `ProfileId`;
it was not a Universal Directory attribute. The assignment failure explicitly identified a blank value.

**Fix observed:** Operator configured the Salesforce Standard User profile mapping.
Group assignment, account creation and later account reactivation worked.
Exact expression/ID is org-specific and is not reproduced or assumed here.
Do not map an Okta profile URL or create a duplicate schema attribute.

**Prevention:** Require a valid least-privilege profile mapping in setup validation; verify
license availability and successful task results before enabling broad group access.

**Separate case:** Global Salesforce username collision. Reconcile an owned existing account
or choose an authorized unique application username. Do not delete accounts or change passwords
as a troubleshooting shortcut.

**Security:** Never publish unredacted logs, cookies, tokens, app IDs, tenant URLs or real user
emails; rotate exposed credentials if necessary.
