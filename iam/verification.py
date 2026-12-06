"""Bounded state polling and evidence. No credentials or external identifiers in reports."""
import time

def poll(jml, login, expected, downstream=None, profile="Standard User",
         timeout=120, original_id=None, sleep=time.sleep, clock=time.monotonic):
    if expected not in ("sales", "engineering", "leaver"):
        raise ValueError("Unsupported expected state")
    if not 1 <= timeout <= 1800:
        raise ValueError("timeout must be 1–1800 seconds")
    deadline = clock() + timeout
    start = clock()
    while True:
        state = jml.inspect(login, include_link=True)
        external_id = state.pop("_external_id", None)
        sales = expected == "sales"
        leaver = expected == "leaver"
        checks = {
            "okta_status": state["status"] == ("DEPROVISIONED" if leaver else "ACTIVE"),
            "department": leaver or state["department"] == ("Sales" if sales else "Engineering"),
            "sales_group": leaver or state["sales_group"] == sales,
            "app_assignment": state["salesforce_assigned"] == sales,
            "group_managed_assignment": not sales or state["application_scope"] == "GROUP",
            "provisioning_complete": not sales or (
                state["assignment_status"] in ("PROVISIONED", "ACTIVE")
                and state["sync_state"] == "SYNCHRONIZED" and state["linked"]
                and bool(state["last_sync"])),
        }
        sf = None
        sf_id = None
        if downstream is not None:
            sf = downstream()
            sf_id = sf.pop("_id", None)
            checks["salesforce_account"] = sf["exists"] and sf.get("active") == sales
            checks["least_privilege_profile"] = not sales or sf.get("profile") == profile
            checks["linked_account_matches"] = not sales or bool(sf_id and sf_id == external_id)
            if original_id is not None:
                checks["same_salesforce_identity"] = sf_id == original_id
        passed = all(checks.values())
        report = {"expected": expected, "passed": passed,
                  "verification": "okta_and_salesforce" if downstream else "okta_only",
                  "elapsed_seconds": round(clock() - start, 3), "checks": checks,
                  "okta": state, "salesforce": sf}
        if passed or clock() >= deadline:
            return report, sf_id
        sleep(min(5, max(0, deadline - clock())))

def cycle(jml, login, downstream, timeout=120, profile="Standard User",
          verify=poll, progress=lambda _: None, group_profile=None):
    """Start with active Sales baseline; stop on failed gates. Never auto-reactivate."""
    if downstream is None:
        raise ValueError("Cycle requires independent Salesforce read-only verification")
    jml._guard(login, True)
    steps = []
    original = None
    def check(label, expected):
        nonlocal original
        report, ident = verify(jml, login, expected, downstream, profile, timeout, original)
        report["step"] = label
        steps.append(report)
        progress(report)
        if original is None and report["passed"]:
            original = ident
        return report["passed"] and bool(original)
    preflight = jml.preflight(profile if group_profile is None else group_profile)
    if not preflight["passed"]:
        return {"passed": False, "preflight": preflight, "steps": steps}
    try:
        if not check("sales_baseline", "sales"):
            return {"passed": False, "preflight": preflight, "steps": steps}
        jml.move(login, "Engineering", True)
        if not check("mover", "engineering"):
            return {"passed": False, "preflight": preflight, "steps": steps}
        jml.move(login, "Sales", True)
        if not check("reverse_mover", "sales"):
            return {"passed": False, "preflight": preflight, "steps": steps}
        jml.leave(login, True)
        return {"passed": check("leaver", "leaver"), "preflight": preflight, "steps": steps}
    except (ValueError, RuntimeError, KeyError) as exc:
        return {"passed": False, "preflight": preflight, "steps": steps, "error_type": type(exc).__name__,
                "message": "Stopped on API or validation error; inspect state before retrying"}
