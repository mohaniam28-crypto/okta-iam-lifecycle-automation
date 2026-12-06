"""Independent downstream check; never writes to Salesforce."""
import re

def user_state(api, version, username, include_id=False):
    if not re.fullmatch(r"v?\d+\.0", version):
        raise ValueError("Invalid Salesforce API version")
    version = "v" + version.removeprefix("v")
    if not re.fullmatch(r"[A-Za-z0-9_.+@-]{1,120}", username):
        raise ValueError("Unsupported Salesforce lab username")
    query = f"SELECT Id,IsActive,Profile.Name,Department FROM User WHERE Username = '{username}' LIMIT 2"
    result, _ = api.request("GET", f"/services/data/{version}/query", {"q": query})
    rows = result["records"]
    if len(rows) > 1:
        raise RuntimeError("Ambiguous Salesforce user")
    if not rows:
        return {"exists": False}
    row = rows[0]
    state = {"exists": True, "active": row["IsActive"], "profile": (row.get("Profile") or {}).get("Name"),
            "department": row.get("Department")}
    if include_id:
        state["_id"] = row["Id"]
    return state
