# Senior Okta IAM interview preparation
Scenario-based practice for PwC-style senior/L3 roles. These are proposed practice questions, not actual verified PwC interview questions. Describe results as hands-on lab work and distinguish planned production designs.

| Question | Suggested answer |
|---|---|
| How does multi-IdP authentication work? | Central Okta discovers the provider through ordered rules or explicit context, validates upstream response, resolves a local account, evaluates local policy, and issues downstream tokens/assertion. |
| Where is AD in this architecture? | Directory/password authority for AD-sourced users. AD Agent handles delegated password; native FastPass and external IdP are separate authentication paths. |
| What is federation broker behavior? | Okta is RP/SP toward external IdPs and issuer/IdP toward apps. Broker architecture is not identical to any product feature called Federation Broker Mode. |
| Why multiple protocols for one Entra tenant? | Different trusts can onboard different applications or migrate authentication methods; both can resolve to one intended central account with verified linking. |
| How does discovery pick one IdP? | First active matching rule wins when discovery runs. Narrow identifier/app condition before broad domain; explicit IdP and existing sessions can take different flow. |
| Are routing rules access control? | No. Enforce assignment, authentication policies and tenant/resource authorization separately. |
| Two IdPs assert same email? | Never automatically assume same human. Use trusted issuer plus stable subject, tenant-specific usernames and controlled linking; verify cross-tenant denial. |
| Account linking vs JIT? | Linking associates an external account with an existing local identity; JIT provisions a new eligible user. Their policies are separate. |
| How did SAML username matching fail? | NameID matched login but auto-link and JIT were disabled. Restricted AUTO, group inclusion and admin exclusion enabled verified link; warning remained for unknown attributes. |
| Why prefer persistent NameID? | It is intended to be stable and opaque across attribute changes. Must actually be emitted as persistent; enabling a checkbox does not turn email-format NameID into persistent. |
| What if IdP sends unknown claims? | Inspect actual claim names/namespace and IdP profile mapping. Determine if a required attribute is missing or warning is nonfatal; correlate with subsequent success. |
| SP vs IdP initiated SAML? | SP sends AuthnRequest and checks response correlation; IdP initiated can send unsolicited assertion. Both require trust/signature/issuer/audience/time validation; protect return URL. |
| RelayState vs InResponseTo? | RelayState carries opaque continuation context; InResponseTo correlates assertion/response to an AuthnRequest. Neither replaces signature or authorization. |
| Why did Entra OIDC return 401? | The code callback was reached but upstream token exchange rejected credentials or other parameters. Secret replacement resolved the lab symptom; exact Entra subcode missing, so do not overstate cause. |
| Which client secret in Postman? | Downstream Okta client secret only if confidential client; Entra client secret belongs to Okta-to-Entra trust. Public clients use PKCE without secret. |
| Org vs custom authorization server? | Org server serves Okta use cases; custom AS for own APIs with intended audience, scopes, claims and access policy. |
| Why additional Okta MFA after Entra? | Upstream trust and local assurance are separate. Claims sharing was off and local policy challenged; configure trust only after validating supported assurance signals. |
| Why did running AD Agent show disconnected? | Windows service process running is not cloud registration/heartbeat. Agent OAuth token request failed with DPoP future-issued proof. |
| What is DPoP? | Key possession proof JWT binds HTTP method/URI and fresh timestamp, helping sender-constrain OAuth tokens; reject replay/invalid timing. |
| How did you prove root cause? | Agent HTTP 400 with invalid_dpop_proof and future-issued JWT, local CMOS clock and NTP drift, then successful resync, agent connectivity and delegated AD auth. |
| Does FastPass require AD? | Not for its own proof, provided account/policy and enrollment permit it; password-required AD validation needs connected agent. No automatic fallback claim. |
| How do you do AD migration or patching? | Approved agent maintenance, two agents minimum per domain, verify polling and delegated authentication, rolling patch with rollback. |
| How do you rotate IdP certificate? | Stage new public trust while old is valid when supported, coordinate activation, validate both initiation types and unaffected tenant, retire old. |
| Stakeholder owns SP cert, what do you do? | Clarify signing/encryption/SLO/TLS purpose, coordinate public trust updates, never request private key; owners test and approve cutover together. |
| Secret rotation vs cert rotation? | Secret authenticates OAuth client to token endpoint; signing cert validates asymmetric signatures. Rotate separately per trust/client, stage and validate then revoke old. |
| How do you troubleshoot SAML Bad Request? | Check issuer/entity ID, exact ACS, certificate, binding, audience, timestamps, response signature, NameID and target user; use redacted capture and System Log. |
| How do you prove actual AD auth? | Verify user/agent delegated authentication success events and password method followed by MFA, not merely SSO or token grant. |
| How do you prevent exited employee access? | Authoritative lifecycle event, suspend/deactivate and remove assignments, revoke sessions/tokens where applicable, confirm downstream deprovisioning and test denial. |
| How do you automate weekly log monitoring? | Scoped service token, pagination, checkpoint time cursor, rate-limit retries, grouping by event and outcome, deduplication, protected report, alert ownership and audit. |
| How do you validate tenant access? | Test distinct users with equal email, wrong tenant route, wrong token audience, group and claims tampering, resource-level denial, and independent sessions. |

## Concise project explanation
“In my Dec 19 lab I configured central Okta as an inbound federation hub for Entra OIDC and SAML and integrated delegated AD password authentication. I verified external authentication, local MFA, JIT and restricted account linking, downstream token issuance, and SAML initiation flows. I diagnosed a disconnected AD Agent from a future-issued DPoP proof, corrected time synchronization, and verified password-plus-Okta Verify through agent logs and System Log. Independent IdPs with duplicate emails, full outage tests and controlled rotations are my next planned validation steps.”
