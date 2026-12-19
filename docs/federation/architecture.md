# Architecture and ownership

## Implemented and planned topology
```mermaid
flowchart LR
  U[User / browser] --> A[OIDC application or Dashboard]
  A --> H[Central Okta OIE hub]
  H --> R[IdP discovery and policies]
  R -->|Internal password| AD[AD Agent to Active Directory]
  R -->|Native authentication| F[Okta Verify / FastPass]
  R -->|Customer A OIDC| E[Microsoft Entra tenant A]
  R -->|Customer A SAML| E
  R -.->|Planned| K[Keycloak tenant B]
  R -.->|Planned| O[External Okta tenant C]
  E -->|Validated identity| H
  AD -->|Credential result| H
  F -->|Authenticator result| H
  H -->|Code then tokens| A
  H --> D[Universal Directory / groups / account links]
```

Central Okta acts as an OIDC relying party or SAML service provider toward upstream Entra. It acts as an OpenID Provider toward the downstream application; a separate downstream SAML integration would make it the IdP for that application. Internal AD is the directory and password authority for AD-sourced accounts when delegated password authentication is used; it is not an upstream SAML/OIDC IdP in this topology. AD need not authenticate external users or validate passwordless Okta proofs. An organization may make AD authoritative for employee lifecycle while accepting trusted external identities for partner users. Do not assume external accounts are AD mastered.

| Responsibility | Owner |
|---|---|
| Employee profile and AD password | AD / directory team |
| External credential and upstream assertion | Customer IdP team |
| Federation trust, routing, matching, local session and MFA | Central Okta |
| Application assignment | Central IAM / application owner |
| Tenant resource access, authorization enforcement | Application and API |
| Certificate/secret rollover | Issuing party and consuming party jointly |

## Authentication vs authorization
The discovery decision selects an upstream route. External authentication success is followed by local account matching, applicable local global session and app authentication policies, then downstream protocol issuance. App assignment and tenant membership are distinct from identity verification. A user reaching the Dashboard does not prove access to a particular business app or tenant. Tenant claims must be derived from protected membership records, not editable email or caller-supplied tenant identifiers; APIs validate issuer, audience, expiration and scopes, then enforce tenant/resource membership on every request. For custom APIs, configure an Okta custom authorization server with appropriate access policies, scopes and server-controlled claims rather than relying on org AS access tokens.

## Identity model (proposed)
Use stable per-provider subject plus trusted provider issuer/tenant as external identity key. Central user IDs remain immutable references. For independent tenant users with equal email, use distinct unique Okta logins (tenant-aware namespace) or separate Okta orgs where stronger isolation is required. Email is a contact attribute, not an ownership proof. The lab used two protocol connections to the same Entra tenant for a single intended person; it did not demonstrate cross-customer separation.

## Failure boundaries
A disconnected AD Agent breaks AD password validation; it need not stop already enrolled passwordless or externally authenticated users when policies permit those methods. This is not automatic failover of password validation to a different IdP. Maintain at least two AD agents per domain in production, monitor connectivity and dependency health, and test policy-specific outages in a change window.
