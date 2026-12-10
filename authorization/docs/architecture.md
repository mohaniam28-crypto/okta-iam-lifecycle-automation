# Hybrid identity and API authorization architecture

## Scope
Educational implementation: Windows Server AD DS supplies employee data, Okta Universal Directory imports the attributes, a custom authorization server issues OAuth access tokens, and a local FastAPI resource server validates and authorizes requests. Web app authorization code flow is verified. Native, SPA and machine-to-machine flows require their own client-specific validation and are outside this report.

```mermaid
flowchart TD
    AD[Active Directory] --> AG[Okta AD Agent]
    AG --> UD[Universal Directory]
    UD --> AS[Custom authorization server]
    UD --> GR[Group assignment and rules]
    GR --> AS
    C[Web OAuth client / Postman] --> AS
    AS --> C
    C --> API[FastAPI resource server]
    AS -->|Public JWKS| API
    API --> DEC{Policy decision}
    DEC -->|Valid and entitled| OK[200]
    DEC -->|Invalid credentials| UN[401]
    DEC -->|Insufficient entitlement| DEN[403]
```

## Separation of duties
| Component | Responsibility |
|---|---|
| AD | Authoritative employee attributes and AD security group memberships |
| Okta AD Agent | Imports AD identity data; delegated authentication is a distinct capability |
| Universal Directory | User profile and Okta group memberships |
| Authorization server | OAuth client access policy, custom scopes, token claims, signing |
| OAuth client | Requests access token using authorization code; protects credentials |
| Resource server | Validates signature, claims and client allowlist, then enforces route-specific entitlement |

## Configuration contract
- `OKTA_ISSUER`: trusted custom authorization server issuer, HTTPS, e.g. `https://your-org.example.test/oauth2/default`.
- `OKTA_AUDIENCE`: exact configured resource audience, e.g. `api://default`.
- `OKTA_ALLOWED_CLIENT_IDS`: comma-separated explicitly approved user application client IDs.
- The API binds to 127.0.0.1:8002; SCIM is a separate service on port 8001.
- Okta access token custom claims: `groups`, `department`, `job_title`, `employee_number`.
- OAuth custom scopes: `finance.read`, `engineering.read`. OIDC scopes are not substitutes for resource API scopes.
- Client ID is an identifier, not a secret. Client secrets and bearer tokens are never committed.

## Enforcement
The validator requires RS256, a key ID, trusted signing keys from the configured issuer, valid signature, exact issuer and audience, subject, expiration, issued-at, client identifier, and nonempty string-list scopes. Optional not-before is validated if supplied. Invalid or malformed credentials result in 401. Missing configuration or unavailable remote signing keys can return 503. The JWKS cache is bounded; unknown keys are handled by the JWT library. The liveness endpoint is public and does not verify Okta reachability.

| Endpoint | Group | Scope | Attribute condition |
|---|---|---|---|
| /api/profile | — | Valid access-token scope claim | — |
| /api/finance | LAB_Finance | finance.read | — |
| /api/engineering | LAB_Engineering | engineering.read | — |
| /api/finance/sensitive | LAB_Finance | finance.read | Finance department AND Senior Financial Analyst title |

Group is evaluated before scope; ABAC evaluates only after both pass. 403 reasons therefore indicate the first failed authorization condition. The Engineering endpoint uses RBAC and scope, not title-based ABAC.

## Mover and residual access
```mermaid
sequenceDiagram
    participant A as AD
    participant O as Okta
    participant C as OAuth client
    participant R as Resource API
    A->>O: Import revised department and title
    O->>O: Reconcile Okta groups
    C->>O: Request fresh access token
    O-->>C: Engineering group and scope
    C->>R: GET Engineering
    R-->>C: 200
    C->>R: GET Finance
    R-->>C: 403
```
The user retains an employee identifier across the transfer. Lab evidence showed the new Okta group and access decision before AD security group cleanup. A separate AD group inspection exposed the stale Finance membership; it was removed and the Engineering membership added. Verify subsequent AD import and downstream AD-based entitlements separately. Do not equate application denial with organization-wide access removal.

## Limitations / production hardening
- Offline signature validation cannot guarantee instant token revocation or immediate evaluation of new attributes. A short lifetime, introspection or suitable revocation controls must be designed according to risk.
- A fresh token demonstrates current issuance, not invalidation of old tokens.
- Do not broaden scope issuance or group rules to make a test pass.
- Apply TLS, secret management, rate limits, monitored key rotation, structured redacted audit logging and availability controls for production deployments.
- Distinct machine principal policies are needed before adding client credentials clients; user groups and attributes cannot be assumed for service tokens.
- No production compliance, performance benchmark, or independent security assessment is claimed.
