# Architecture and design decisions
**Lab checkpoint:** 9 December 2026 | Mohana Prasad

## 1. Portfolio system boundaries
```mermaid
flowchart TD
    AD[Windows Server AD DS and DNS] <-->|Credential validation / import| AG[Okta AD Agent]
    AG <-->|Outbound HTTPS session| UD[Okta Universal Directory]
    UD --> GR[Group rules and app assignments]
    GR --> SA[SCIM connector]
    SA <-->|HTTPS / Bearer| CF[Cloudflare tunnel]
    CF <--> API[FastAPI SCIM target]
    API <--> DB[(SQLite)]
    GR --> AP[SAML and OIDC applications]
    UD --> LOG[Okta System Log]
    SA --> TASK[Provisioning tasks]
```
This is the **portfolio reference architecture**, combining lab modules.
AD import and delegated auth were verified in a separate exercise. The
SCIM JML test used Okta-native synthetic profiles, not an AD-driven account.
The diagram is not proof of continuous end-to-end AD to SCIM propagation.

| Layer | Responsibility | Lab implementation |
|---|---|---|
| Identity source | Directory, credential validation | Windows Server 2022 AD DS / single DC; separate native Okta profiles |
| Connector | AD communication | Okta AD Agent on Windows; outbound HTTPS |
| Identity management | Profiles, mappings, group rules | Universal Directory |
| Access assignment | App entitlement | Separate assignment group |
| Provisioning | Target lifecycle | Header Auth SCIM 2.0 connector |
| Transport | Public HTTPS ingress to lab | Temporary tunnel forwarding to loopback |
| Resource API | Users, Groups, SCIM responses | Python FastAPI/Uvicorn |
| Persistence | Durable lab state | SQLite users and scim_groups tables |
| Observability | Request and tenant evidence | Uvicorn, Postman, System Log, Tasks |
| Regression | Simulate protocol client | unittest + pytest, temporary DBs |

## 2. AD integration (separate validated module)
```mermaid
sequenceDiagram
    participant U as User
    participant O as Okta
    participant A as AD Agent
    participant D as Domain Controller
    U->>O: Sign in
    O->>A: Delegated authentication request
    A->>D: Validate AD credentials
    D-->>A: Result
    A-->>O: Success or failure
    O-->>U: Continue configured sign-on policy
```
AD credentials are validated by AD, not by the application's SCIM server.
An import reads selected users/groups into Okta; profile sourcing and mapping
govern subsequent updates. JIT creates/updates eligible profiles during login
when configured; it is distinct from scheduled import and delegated authentication.

Prior recorded evidence: domain corp.example.test; DC01, DNS, SYSVOL/NETLOGON,
six department OUs/groups, AD agent registered Active; Alice (EMP1001)
imported, six groups imported, initial credential validation False then True
after reset/unlock, later AD agent authentication SUCCESS. AD mover,
disable/re-enable actions and later Finance token preview were documented.
The 8 Dec hands-on guide flags incomplete evidence for every downstream JML
transition. JIT creation, multi-agent/DC failover and password sync not proven.

## 3. Outbound SCIM lifecycle
```mermaid
sequenceDiagram
    participant O as Okta
    participant S as SCIM API
    participant D as SQLite
    O->>S: GET Users filter userName eq login
    S->>D: Lookup normalized username
    D-->>S: Existing resource or no match
    S-->>O: 200 ListResponse
    alt No matching account
        O->>S: POST Users
        S->>D: Insert unique account + UUID
        S-->>O: 201 resource
    else Existing inactive account
        O->>S: PATCH active=true
        S->>D: Update same resource
        S-->>O: 200 resource
    end
    O->>S: PUT profile or PATCH active=false
    S->>D: Persist updated state
    S-->>O: 200 resource
```
The actual lab connector used GET/POST/PUT/PATCH. Different connector types can
use different update methods. SCIM is provisioning; SAML/OIDC are federation,
not equivalents. Revoking a SCIM account does not by itself prove that an
independent application session or issued access token has been revoked.

## 4. Assignment and group push
```mermaid
flowchart TD
    P[Profile department / scoped rule] --> A[SCIM_ASSIGN_Lab]
    P --> F[SCIM_PUSH_Finance]
    P --> E[SCIM_PUSH_Engineering_V2]
    A --> U[Provision target user]
    U --> M[Stable target user ID]
    F --> G[Push target groups]
    E --> G
    M --> G
```
Assignment controls whether the target user is provisioned. Push groups control
target membership. One group is not used for both purposes. Target membership
references the target SCIM user ID, not the Okta ID. During the leaver scenario
remove memberships first, then remove assignment; this avoids dangling access
or ordering issues in connectors that cannot update an unassigned user.
Group rules were limited to a synthetic username to avoid affecting real users.

| State | Department | App assignment | Finance membership | Engineering membership | Target active |
|---|---|---|---|---|---|
| Join | Finance | Yes | Yes | No | true |
| Move | Engineering | Yes | No | Yes | true |
| Prepare offboarding | Offboarding-Lab | Yes | No | No | not yet deactivated |
| Leave | Terminated-Lab | No | No | No | false |
| Rehire | Finance | Yes | Yes | No | true |

The stored department after deprovisioning was Offboarding-Lab, because
unassignment stopped subsequent profile update. The Okta user remained active
intentionally: only application-level offboarding was tested.

## 5. Identifier and mapping contract
| Field | Meaning |
|---|---|
| SCIM id | Server-generated UUID, stable across updates/reactivation |
| externalId | Client-provided external reference (Okta user ID when sent) |
| userName | Login and equality lookup; case-insensitive uniqueness in lab |
| name / emails / displayName / title | Core profile fields |
| enterprise extension | employeeNumber, department, organization |
| active | Target account lifecycle flag (not a token/session revocation) |
| Group members[].value | SCIM user ID |
| meta | created, lastModified, location, resourceType |

Core schema: urn:ietf:params:scim:schemas:core:2.0:User.
Enterprise schema: urn:ietf:params:scim:schemas:extension:enterprise:2.0:User.
The lab stores JSON with normalized indexed login/name. Group updates use a
transaction and check member references; rejected group PATCH is tested atomic.
No complete cross-resource consistency model or distributed transaction is claimed.

## 6. Reconciliation
```mermaid
flowchart TD
    I[Okta Import Now] --> L[GET Users paginated]
    L --> M{Existing identity matches?}
    M -->|Exact| C[Confirm existing assignment]
    M -->|None| N[Review new account]
    M -->|Uncertain| R[Manual review]
    C --> V[Verify same target ID]
    N --> V2[Verify new Okta account]
```
Confirmed an existing exact match and a target-only new user. No automated
profile-source policy changes were made for this exercise. Repeat import is a
recommended additional acceptance test.

## 7. Failure handling and production design considerations
The controlled outage stopped Uvicorn while leaving the tunnel running.
Okta received Bad Gateway during user verification. The failure appeared in
System Log and Tasks. Restarting, followed by retry, produced GET 200 and POST
201, with no remaining assignment errors and prior records retained.
The public health route is process liveness, not a DB readiness proof.

For production: stable DNS/TLS, managed secrets, least-privilege credentials,
database backups and HA, bounded requests, rate limits, monitoring/alerts,
redacted correlation IDs, full schema/protocol conformance tests, staged
rollouts and a durable reconciliation process. Retry transient 429/5xx with
bounded backoff/jitter and Retry-After where present; lookup first after an
ambiguous create to avoid duplicates. Don't blindly retry permanent 4xx.

## References
- https://developer.okta.com/docs/api/openapi/okta-scim/guides/scim-20
- https://help.okta.com/en-us/content/topics/users-groups-profiles/usgp-group-push-prerequisites.htm
- https://help.okta.com/okta_help.htm?id=ext_Directory_Using_Group_Push&type=oie
- https://help.okta.com/en-us/Content/topics/security/enable_delegated_auth.htm
- https://help.okta.com/en-us/Content/topics/directory/ad-agent-configure-import.htm
- https://www.rfc-editor.org/rfc/rfc7643
- https://www.rfc-editor.org/rfc/rfc7644
