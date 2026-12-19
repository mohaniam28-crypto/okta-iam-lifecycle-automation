# References and boundaries
Official documentation consulted for configuration and design guidance; live tenant behavior and available options may differ by engine, licensing and feature rollout. Lab evidence comes from the user's supplied Dec 19, 2026 logs, API response excerpts, configuration text and prior trace analysis, not from these public sources.

- Okta: [Identity Provider routing rules](https://help.okta.com/oie/en-us/Content/topics/security/identity_provider_discovery.htm)
- Okta: [Add a SAML Identity Provider](https://help.okta.com/oie/en-us/content/topics/security/idp-add-saml.htm)
- Okta Developer: [Enterprise OIDC provider](https://developer.okta.com/docs/guides/add-an-external-idp/openidconnect/main/)
- Okta Developer: [External identity providers and linking/JIT](https://developer.okta.com/docs/concepts/identity-providers/)
- Okta: [Manage signing certificates](https://help.okta.com/en-us/content/topics/apps/manage-signing-certificates.htm) (check Identity Engine version in actual org)
- IETF: [RFC 9449 – OAuth DPoP](https://www.rfc-editor.org/rfc/rfc9449.html)

For production time hierarchy, credential lifetime and Entra certificate rollover, consult current Microsoft Learn Windows Time Service and Entra enterprise application documentation and the organization's approved change procedures before execution. The lab command sequence is historical evidence, not a blanket production instruction.
