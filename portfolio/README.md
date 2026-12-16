# Mohan Prasad

**Identity & Access Management · Python automation · Platform reliability**

I bring 14 years of engineering experience across system testing, automation and infrastructure, including six years of technical leadership. My current focus is identity security. I use Python and API tests to answer a practical question — when access changes in Okta, what actually changes in the application?

## Featured lab · Okta and Salesforce

**Can a returning employee regain access without creating a second Salesforce account?**

I tested this in a personal lab using Okta group rules, a Salesforce provisioning connector and a Python CLI. SAML handled sign-in. The native Salesforce connector used OAuth for provisioning.

| Scenario | What I verified |
| --- | --- |
| Joiner | Created a staged user, checked activation and confirmed Salesforce provisioning in a separate onboarding run. |
| Department change | Moving out of Sales removed the application assignment and deactivated the Salesforce account. |
| Return to Sales | After correcting the profile mapping, the same Salesforce user ID became active again. |
| Leaver | Checked Okta deprovisioning and confirmed the downstream account was inactive. |

### A failure worth investigating

On the first return to Sales, group membership came back but provisioning remained out of sync. The Salesforce profile mapping on the group assignment was blank. I mapped the Standard User profile and repeated the cycle with an existing active test identity.

I then added a Python preflight check that blocks changes when the profile is missing or unexpected. I tested that guard offline. The successful live lab run preceded the guard.

## What I’m exploring next

- **Non-human identity** — Obtained a DPoP-bound OAuth token in an Okta service-app lab. Resource access validation is still in progress.
- **Workload identity** — Designing an AWS lab for temporary credentials, EKS Pod Identity and Terraform role policies.
- **Agentic identity** — Mapping delegated permissions and tool authorization for a read-only banking scenario.

These are independent learning projects. My professional background includes Python regression automation, CI/CD, network system testing and technical leadership.
