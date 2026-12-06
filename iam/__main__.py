import argparse
import json
import os
import sys
import time
from .client import Client
from .jml import JML
from .salesforce import user_state

def main():
    p = argparse.ArgumentParser(description="Okta Salesforce lifecycle lab. Writes default to dry run.")
    p.add_argument("action", choices=["inspect", "join", "move", "leave", "verify", "events"])
    p.add_argument("--login", required=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--first-name", default="Lab")
    p.add_argument("--last-name", default="Test")
    p.add_argument("--email")
    p.add_argument("--department", choices=["Sales", "Engineering"])
    p.add_argument("--expected", choices=["sales", "engineering", "leaver"])
    p.add_argument("--sf-username")
    p.add_argument("--since")
    p.add_argument("--until")
    p.add_argument("--timeout", type=int, default=120)
    a = p.parse_args()
    env = os.environ
    if a.action in ("join", "move", "leave") and not a.apply:
        print(json.dumps({"dry_run": True, "action": a.action, "department": a.department}))
        return 0
    if a.action == "join" and not a.email:
        p.error("join requires --email controlled by the tester")
    if a.action == "move" and not a.department:
        p.error("move requires --department")
    access = env.get("OKTA_ACCESS_TOKEN")
    auth = "Bearer " + access if access else "SSWS " + env.get("OKTA_API_TOKEN", "")
    api = Client(env["OKTA_ORG"], auth)
    jml = JML(api, env["SALESFORCE_APP_ID"], env["SALES_GROUP_ID"], env.get("LAB_TEST_LOGIN", ""))
    if a.action == "join":
        result = jml.join(a.login, a.first_name, a.last_name, a.email, a.apply)
    elif a.action == "move":
        result = jml.move(a.login, a.department, a.apply)
    elif a.action == "leave":
        result = jml.leave(a.login, a.apply)
    elif a.action == "events":
        if not a.since or not a.until:
            p.error("events requires bounded ISO UTC --since and --until")
        result = list(jml.events(a.login, a.since, a.until))
    elif a.action == "inspect":
        result = jml.inspect(a.login)
    else:
        if not a.expected or not a.sf_username:
            p.error("verify requires --expected and --sf-username")
        if not 1 <= a.timeout <= 600:
            p.error("timeout must be 1–600 seconds")
        sf = Client(env["SF_INSTANCE_URL"], "Bearer " + env["SF_ACCESS_TOKEN"])
        deadline = time.monotonic() + a.timeout
        while True:
            state = jml.inspect(a.login)
            downstream = user_state(sf, env["SF_API_VERSION"], a.sf_username)
            sales = a.expected == "sales"
            leaver = a.expected == "leaver"
            checks = {
                "okta_status": state["status"] == ("DEPROVISIONED" if leaver else "ACTIVE"),
                "department": leaver or state["department"] == ("Sales" if sales else "Engineering"),
                "sales_group": leaver or state["sales_group"] == sales,
                "app_assignment": state["salesforce_assigned"] == sales,
                "salesforce_account": downstream["exists"] and downstream.get("active") == sales,
                "least_privilege_profile": not sales or downstream.get("profile") == env.get("SF_EXPECTED_PROFILE", "Standard User"),
                "group_managed_assignment": not sales or state.get("application_scope") == "GROUP"
            }
            result = {"expected": a.expected, "checks": checks, "okta": state, "salesforce": downstream}
            if all(checks.values()) or time.monotonic() >= deadline:
                print(json.dumps(result, indent=2))
                return 0 if all(checks.values()) else 1
            time.sleep(5)
    print(json.dumps(result, indent=2))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, KeyError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        sys.exit(2)
