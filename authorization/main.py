"""Okta custom authorization-server resource API (educational lab)."""
import os
import math
from functools import lru_cache
from urllib.parse import urlsplit

from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

app = FastAPI(title="Okta IAM Authorization Lab")
security = HTTPBearer(auto_error=False)

def config():
    issuer = os.getenv("OKTA_ISSUER", "").rstrip("/")
    audience = os.getenv("OKTA_AUDIENCE", "api://default").strip()
    clients = frozenset(x.strip() for x in os.getenv(
        "OKTA_ALLOWED_CLIENT_IDS", "").split(",") if x.strip())
    try:
        parsed = urlsplit(issuer)
    except ValueError:
        raise HTTPException(503, "Authorization API configuration incomplete")
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment
            or len(parsed.path.split("/")) != 3
            or not parsed.path.startswith("/oauth2/")
            or not parsed.path.split("/")[-1] or not audience or not clients):
        raise HTTPException(503, "Authorization API configuration incomplete")
    return issuer, audience, clients

@lru_cache(maxsize=4)
def jwks_for(issuer):
    # Trusted configuration only; never derive the URL from unverified claims.
    return PyJWKClient(f"{issuer}/v1/keys", timeout=10, cache_jwk_set=True,
                       lifespan=300)

def unauthorized():
    return HTTPException(401, "Invalid or expired access token",
                         headers={"WWW-Authenticate": "Bearer"})

def strings(value):
    return isinstance(value, list) and all(
        isinstance(v, str) and bool(v.strip()) for v in value)

def validate_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials is None:
        raise HTTPException(401, "Access token required",
                            headers={"WWW-Authenticate": "Bearer"})
    issuer, audience, clients = config()
    token = credentials.credentials
    try:
        header = jwt.get_unverified_header(token)
        if (header.get("alg") != "RS256" or
                not isinstance(header.get("kid"), str) or not header["kid"]):
            raise jwt.InvalidTokenError("Unsupported JWT header")
        signing_key = jwks_for(issuer).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, signing_key.key, algorithms=["RS256"],
            audience=audience, issuer=issuer,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "scp", "cid"],
                     "strict_aud": True},
        )
        # Okta access-token shape; an ID token is not an API credential.
        if any(type(claims[k]) not in (int, float) or not math.isfinite(claims[k])
               for k in ("exp", "iat", "nbf") if k in claims):
            raise jwt.InvalidTokenError("Invalid NumericDate")
        if (not strings(claims["scp"]) or not claims["scp"]
                or not isinstance(claims["sub"], str) or not claims["sub"].strip()
                or not isinstance(claims["cid"], str) or claims["cid"] not in clients):
            raise jwt.InvalidTokenError("Invalid access token claims")
        return claims
    except PyJWKClientConnectionError:
        raise HTTPException(503, "Unable to retrieve signing keys")
    except (jwt.InvalidTokenError, PyJWKClientError, ValueError, TypeError, OverflowError):
        raise unauthorized()

def check_access(claims, group, scope):
    groups = claims.get("groups", [])
    scopes = claims.get("scp", [])
    if not strings(groups) or group not in groups:
        raise HTTPException(403, "Required group membership missing")
    if scope not in scopes:
        raise HTTPException(403, "Insufficient scope",
                            headers={"WWW-Authenticate":
                                     f'Bearer error="insufficient_scope", scope="{scope}"'})

@app.get("/health")
def health():
    return {"status": "healthy"}  # liveness; no JWT or JWKS operation

@app.get("/api/profile")
def profile(claims=Depends(validate_token)):
    return {
        "username": claims.get("sub"),
        "groups": claims.get("groups", []),
        "department": claims.get("department"),
        "job_title": claims.get("job_title"),
        "employee_number": claims.get("employee_number"),
        "scopes": claims.get("scp", [])
    }

@app.get("/api/finance")
def finance(claims=Depends(validate_token)):
    check_access(claims, "LAB_Finance", "finance.read")
    return {"message": "Finance access granted", "authorization": "RBAC"}

@app.get("/api/engineering")
def engineering(claims=Depends(validate_token)):
    check_access(claims, "LAB_Engineering", "engineering.read")
    return {"message": "Engineering access granted", "authorization": "RBAC"}

@app.get("/api/finance/sensitive")
def sensitive_finance(claims=Depends(validate_token)):
    check_access(claims, "LAB_Finance", "finance.read")
    if (claims.get("department") != "Finance"
            or claims.get("job_title") != "Senior Financial Analyst"):
        raise HTTPException(403, "ABAC policy denied access")
    return {"message": "Sensitive finance access granted",
            "authorization": "RBAC + ABAC"}
