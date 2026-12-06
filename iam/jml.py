"""Drive identity lifecycle, leaving group membership and app provisioning to Okta."""
from urllib.parse import quote
from .client import ApiError

def segment(value):
    return quote(value, safe="")

class JML:
    def __init__(self, api, app_id, group_id, test_login=""):
        if not app_id or not group_id:
            raise ValueError("Configure SALESFORCE_APP_ID and SALES_GROUP_ID")
        self.api, self.app_id, self.group_id, self.test_login = api, app_id, group_id, test_login

    def user(self, login):
        return self.api.request("GET", f"/api/v1/users/{segment(login)}")[0]

    def inspect(self, login, include_link=False):
        user = self.user(login)
        uid = segment(user["id"])
        groups = list(self.api.pages(f"/api/v1/users/{uid}/groups"))
        try:
            assignment = self.api.request("GET", f"/api/v1/apps/{segment(self.app_id)}/users/{uid}")[0]
        except ApiError as e:
            if e.status != 404:
                raise
            assignment = None
        state = {"status": user["status"], "department": user["profile"].get("department"),
                "sales_group": any(g["id"] == self.group_id for g in groups),
                "salesforce_assigned": assignment is not None,
                "assignment_status": assignment.get("status") if assignment else None,
                "application_scope": assignment.get("scope") if assignment else None,
                "sync_state": assignment.get("syncState") if assignment else None,
                "linked": bool(assignment and assignment.get("externalId")),
                "last_sync": assignment.get("lastSync") if assignment else None}
        if include_link:
            state["_external_id"] = assignment.get("externalId") if assignment else None
        return state

    def preflight(self, expected_profile="Standard User"):
        """Read the persistent app-group configuration, not a user override."""
        if not isinstance(expected_profile, str) or not expected_profile.strip():
            raise ValueError("Configure a nonblank expected Salesforce group profile")
        try:
            assignment = self.api.request(
                "GET", f"/api/v1/apps/{segment(self.app_id)}/groups/{segment(self.group_id)}")[0]
        except ApiError as e:
            if e.status != 404:
                raise
            assignment = None
        value = ((assignment or {}).get("profile") or {}).get("profile")
        present = isinstance(value, str) and bool(value.strip())
        checks = {"group_assignment_exists": assignment is not None,
                  "group_profile_present": present,
                  "group_profile_matches": present and value == expected_profile}
        return {"passed": all(checks.values()), "checks": checks,
                "message": ("Group profile configuration verified" if all(checks.values())
                            else "Check Salesforce app group assignment Profile URL before lifecycle writes")}

    def _guard(self, login, apply):
        if not apply:
            return False
        if not self.test_login or login != self.test_login:
            raise ValueError("Write denied: login must match the explicit lab test allowlist")
        return True

    def join(self, login, first_name, last_name, email, apply=False):
        if not self._guard(login, apply):
            return {"plan": "create staged lab identity; activate via approved welcome process"}
        try:
            self.user(login)
        except ApiError as e:
            if e.status != 404:
                raise
        else:
            raise ValueError("User already exists; refusing to overwrite")
        self.api.request("POST", "/api/v1/users", params={"activate": "false"}, body={"profile": {
            "login": login, "firstName": first_name, "lastName": last_name, "email": email,
            "department": "Sales"}})
        return {"result": "staged; activate manually and complete enrollment"}

    def activate(self, login, apply=False, reactivate=False):
        if not self._guard(login, apply):
            return {"plan": "send activation email to dedicated lab identity"}
        u = self.user(login)
        if u["status"] in ("ACTIVE", "PROVISIONED"):
            return {"result": "already active or enrollment pending"}
        if u["status"] != "STAGED" and not (reactivate and u["status"] == "DEPROVISIONED"):
            raise ValueError("Activation requires STAGED user; DEPROVISIONED requires --reactivate")
        if u["profile"].get("email", "").lower() != login.lower():
            raise ValueError("Activation blocked: primary email must match controlled lab login")
        self.api.request("POST", f"/api/v1/users/{segment(u['id'])}/lifecycle/activate",
                         params={"sendEmail": "true"})
        return {"result": "activation initiated; complete enrollment via email"}

    def move(self, login, department, apply=False):
        if department not in ("Sales", "Engineering"):
            raise ValueError("Only Sales and Engineering supported in this lab")
        if not self._guard(login, apply):
            return {"plan": "update department", "department": department}
        u = self.user(login)
        if u["status"] != "ACTIVE":
            raise ValueError("Mover requires active user")
        if u["profile"].get("department") == department:
            return {"result": "no change"}
        self.api.request("POST", f"/api/v1/users/{segment(u['id'])}", body={"profile": {"department": department}})
        return {"result": "submitted; poll verification"}

    def leave(self, login, apply=False):
        if not self._guard(login, apply):
            return {"plan": "deactivate dedicated lab user (not delete)"}
        u = self.user(login)
        if u["status"] == "DEPROVISIONED":
            return {"result": "already deactivated"}
        if u["status"] != "ACTIVE":
            raise ValueError("Expected active lab user")
        self.api.request("POST", f"/api/v1/users/{segment(u['id'])}/lifecycle/deactivate", params={"sendEmail": "false"})
        return {"result": "deactivation submitted; poll verification"}

    def events(self, login, since, until):
        uid = self.user(login)["id"]
        for event in self.api.pages("/api/v1/logs", {"filter": f'target.id eq "{uid}" or actor.id eq "{uid}"',
                                                    "since": since, "until": until, "limit": 100}):
            # Exclude raw debug context, tokens, actor, target, identifiers and IPs.
            yield {"published": event.get("published"), "type": event.get("eventType"),
                   "result": event.get("outcome", {}).get("result")}
