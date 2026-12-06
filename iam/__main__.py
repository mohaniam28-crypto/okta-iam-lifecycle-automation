import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone
from .verification import poll, cycle
from .client import Client
from .jml import JML
from .salesforce import user_state

def main():
    p = argparse.ArgumentParser(description="Okta Salesforce lifecycle lab. Writes default to dry run.")
    p.add_argument("action", choices=["inspect", "join", "move", "leave", "verify", "events", "activate", "wait", "cycle", "preflight"])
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
    p.add_argument("--reactivate", action="store_true")
    p.add_argument("--report", action="store_true", help="Write sanitized JSON under evidence/")
    a = p.parse_args()
    env = os.environ
    if a.action in ("join", "move", "leave", "activate", "cycle") and not a.apply:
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
    expected_profile = env.get("SF_EXPECTED_PROFILE", "Standard User")
    group_profile = env.get("SF_GROUP_PROFILE") or expected_profile
    if a.action == "preflight":
        result = jml.preflight(group_profile)
        print(json.dumps(result, indent=2))
        return 0 if result["passed"] else 1
    if a.action == "activate":
        result = jml.activate(a.login, a.apply, a.reactivate)
    elif a.action == "join":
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
        if a.action != "cycle" and not a.expected:
            p.error("wait/verify requires --expected")
        if not 1 <= a.timeout <= 1800:
            p.error("timeout must be 1–1800 seconds")
        downstream = None
        if a.action in ("verify", "cycle"):
            if not a.sf_username:
                p.error("verify/cycle requires --sf-username")
            sf = Client(env["SF_INSTANCE_URL"], "Bearer " + env["SF_ACCESS_TOKEN"])
            downstream = lambda: user_state(sf, env.get("IAM_SF_API_VERSION") or env.get("SF_API_VERSION", "65.0"), a.sf_username, include_id=True)
        if a.action == "cycle":
            started = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            result = cycle(jml, a.login, downstream, a.timeout,
                           expected_profile, group_profile=group_profile,
                           progress=lambda r: print(f'{r["step"]}: {"PASS" if r["passed"] else "FAIL"}', file=sys.stderr))
            if not result.get("steps") and result.get("preflight", {}).get("passed") is False:
                print("preflight: FAIL (no lifecycle writes performed)", file=sys.stderr)
            ended = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            try:
                result["audit_events"] = list(jml.events(a.login, started, ended))
                result["audit_collection"] = "collected; recent events may arrive later"
            except (ValueError, RuntimeError, KeyError):
                result["audit_collection"] = "unavailable; run events separately"
        else:
            result, _ = poll(jml, a.login, a.expected, downstream,
                             expected_profile, a.timeout)
        if a.report:
            folder = Path("evidence")
            folder.mkdir(exist_ok=True)
            path = folder / (a.action + "-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".json")
            path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(f"Report: {path}", file=sys.stderr)
        print(json.dumps(result, indent=2))
        return 0 if result["passed"] else 1
    print(json.dumps(result, indent=2))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, KeyError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        sys.exit(2)
