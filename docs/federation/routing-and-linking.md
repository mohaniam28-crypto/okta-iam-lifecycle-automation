# IdP discovery, local policy and account linking

## Routing decision
Admin Console > Security > Identity Providers > Routing Rules. Rules are evaluated in order; the first applicable active rule wins when discovery is invoked. The following is a redacted logical reconstruction, not an exported rule list.

| Order | Condition | Provider |
|---|---|---|
| 1 | Exact lab partner identifier, e.g. `^alice\.partner@partner-a\.example\.test$` | LAB_Entra_SAML_IdP |
| 2 | Remaining partner A domain | Customer_A_Entra_ID |
| 3 | Employee domain corp.example.test | Okta (AD password or native authenticator according to policy) |
| 4 | Default | Okta |
| Future | Tenant B and C unique trusted context | Keycloak / external Okta |

The narrow SAML rule precedes the broad OIDC rule. Use exact anchored matching and escape dots; values here are synthetic. Restrict applicable apps when possible; broad lab routing is not a tenant security boundary. Explicit IdP parameters, existing sessions, and unsolicited SAML can follow different paths. Use sign-in policies and app assignments independently. A user with identical email in multiple tenants cannot be unambiguously routed using email-domain matching alone. Design tenant-specific entry routes or an approved tenant selector, then validate membership against immutable identity.

## Local policies observed
- Global session policy `LAB_Adaptive_Authentication` with `LAB_New_Behavior` rule returned CHALLENGE; factor mode 2FA. New Device and sometimes New IP triggered; medium risk/anomalous device. Challenge list included Password and Okta Verify signed_nonce. A challenge list is not proof of both methods completing.
- Application authentication policy `LAB_OIDC_Authentication`, catch-all 2FA, local verification. Lab policy experiments included password-only and passwordless routes.
- Dedicated AD testing required password/IdP plus another factor and user interaction. For AD-sourced user, password routed through the agent; verify provider event. A password/IdP condition may accept federation for an external user; do not apply the assumption that it always requires an AD password.
- Entra users encountered Okta Verify after upstream success. Upstream claims trust was disabled. Do not weaken MFA to avoid a second challenge without an approved assurance design.

## Account linking: what actually happened
1. OIDC JIT created an active external user and assigned TENANT_A_ENTRA_USERS. OIDC automatic account linking DISABLED.
2. SAML initially matched email-format NameID against existing Okta login but automatic linking DISABLED and JIT DISABLED. API confirmed no link. Native fallback could still sign user in.
3. Enabled SAML automatic linking with inclusion group TENANT_A_ENTRA_USERS and exclusion of admins. API confirmed AUTO and filter; subject regex remained empty. This is distinct from a routing regex.
4. Next SAML login created a second provider link to the **same** Okta user ID. Subsequent mapped attributes appeared in SAML IdP user profile.
5. Planned hardening: disable auto-link after approved migration, validate existing link still works, test unauthorized new matching user fails, then restrict/monitor. Existing links may survive disabling automatic linking.

## Two independent IdPs, identical email (pending)
Different people with the same email must not be merged. Same person with two providers requires deliberate proof that both accounts belong to that person. A provider can assert an email that happens to match an existing privileged local account; global auto-link by email risks account takeover, even if signature is valid.

Suggested design:
- Per tenant configure trust with pinned issuer and audience; use issuer + immutable subject (OIDC sub; Entra tenant/object identity where appropriate; SAML persistent NameID if supported).
- Preprovision separate unique central logins using tenant-aware namespaces, or separate Okta orgs for stronger isolation. Ensure JIT produces the intended unique login; maintain an independent protected tenant membership record.
- Disable unrestricted automatic linking. Approve a link only with authoritative ownership evidence and controlled change process; avoid linking admin accounts.
- Route using tenant-specific app/entry context or approved selection; validate tenant after sign-in. Even a forced `idp` selection must not grant a tenant assignment.
- Do not assign elevated privileges based solely on user-editable or unverified inbound claims.

### Lab plan
1. Create an isolated second IdP (external Okta or Keycloak), with a test user whose contact email equals the first IdP user. Distinct stable subjects.
2. Preprovision two distinct local users and groups; record IDs and existing links.
3. Turn off broad auto-link and use non-admin, least-privilege test apps. Authenticate each through its intended route in fresh sessions.
4. Query both IdP user-link APIs. Expect distinct Okta IDs, correct groups and separate app grants.
5. Try routing the other identity to tenant A; attempt accessing tenant A resource from tenant B. Expect policy/access denial even when authentication succeeds.
6. Verify no new link or duplicate undesired account. Test guest, missing email, changed email, existing sessions, explicit IdP parameter, and JIT duplicate login handling. Preserve sanitized evidence.
7. Test intentionally linking the same verified person separately; check asset ownership and approval, link, validate, then rollback in lab only.

See [test matrix](test-matrix.md). These are planned tests, not completed results.
