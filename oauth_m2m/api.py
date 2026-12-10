"""Machine-only resource server; run separately from the human-user API."""
import os
from fastapi import Depends, FastAPI, HTTPException
from authorization.main import validate_token

app = FastAPI(title="IAM Machine Identity Lab")


def service_identity(claims=Depends(validate_token)):
    service_id = os.getenv("OKTA_M2M_CLIENT_ID", "").strip()
    if not service_id:
        raise HTTPException(503, "Machine identity configuration incomplete")
    # Okta omits uid for tokens without an end user. Restrict this API to the
    # dedicated client even if another ID is accidentally added to the allowlist.
    if claims.get("cid") != service_id or "uid" in claims:
        raise HTTPException(403, "Machine identity required")
    return claims


def require_scope(claims, scope):
    if scope not in claims["scp"]:
        raise HTTPException(403, "Insufficient scope",
                            headers={"WWW-Authenticate":
                                     f'Bearer error="insufficient_scope", scope="{scope}"'})


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/api/service/status")
def status(claims=Depends(service_identity)):
    require_scope(claims, "automation.status")
    return {"identity": "service", "client_id": claims["cid"],
            "scopes": claims["scp"], "status": "healthy"}


@app.get("/api/service/jobs")
def jobs(claims=Depends(service_identity)):
    require_scope(claims, "automation.read")
    return {"jobs": [{"id": "demo-001", "status": "ready"}]}


@app.post("/api/service/jobs")
def create_job(claims=Depends(service_identity)):
    require_scope(claims, "automation.write")
    return {"message": "Write authorization granted (dry run; no mutation)"}
