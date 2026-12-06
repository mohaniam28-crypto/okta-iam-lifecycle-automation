# RCA — automatic assignment blocked by blank Salesforce profile

**Observed error:** App could not be assigned automatically. Blank is an invalid value for profile field (code blank).

**Symptoms:** Group-based assignments had warnings; individual assignments did not.
Group rules added users correctly, but Salesforce access was unavailable.

**Isolation:** Verified authentication, group rule, group-to-application assignment, user inheritance,
and provisioning tasks. The Salesforce app schema exposed `profile`, referencing `ProfileId`;
it was not a Universal Directory attribute. The assignment failure explicitly identified a blank value.

**Fix observed:** Operator selected Standard User in the Salesforce app's
Assignments → Groups → Edit Group Assignment → Profile URL field. Read-only
REST checks confirmed Standard User at group and app-user level. Subsequent
four-stage live cycle passed, including reactivation of the original Salesforce
identity and final downstream inactivity. The exact recovery trigger for the
previous staged assignment was not observed. The Salesforce ID is org-specific
and omitted. Preserve existing administrator profiles before group-wide changes.

Official reference: [Okta support — blank Salesforce profile assignment](https://support.okta.com/help/s/article/encountered-a-salesforce-application-assignment-error-blank-is-an-invalid-value-for-profile-field-code-blank?language=en_US).
Do not map an Okta profile URL or create a duplicate schema attribute.

**Prevention:** Run the read-only `preflight` command. The cycle now checks the
persistent group value before writes and rejects missing or unexpected profiles.
Independent downstream verification is still required; verify
license availability and successful task results before enabling broad group access.

**Separate case:** Global Salesforce username collision. Reconcile an owned existing account
or choose an authorized unique application username. Do not delete accounts or change passwords
as a troubleshooting shortcut.

**Security:** Never publish unredacted logs, cookies, tokens, app IDs, tenant URLs or real user
emails; rotate exposed credentials if necessary.
