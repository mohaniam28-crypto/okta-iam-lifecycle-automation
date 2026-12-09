"""Standalone SCIM 2.0 user-provisioning lab (not a production service)."""
import copy
import hmac
import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse

BASE = "/scim/v2"
CORE = "urn:ietf:params:scim:schemas:core:2.0:User"
MSG = "urn:ietf:params:scim:api:messages:2.0:"
ENTERPRISE = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
FIELDS = {"userName", "name", "displayName", "nickName", "profileUrl",
          "title", "userType", "preferredLanguage", "locale", "timezone",
          "active", "emails", "phoneNumbers", "addresses", "externalId",
          ENTERPRISE}
app = FastAPI(title="IAM SCIM 2.0 Lab", docs_url=None, redoc_url=None, openapi_url=None)

class SCIMError(Exception):
    def __init__(self, status, detail, kind=None):
        self.status, self.detail, self.kind = status, detail, kind

def response(data, status=200, headers=None):
    return JSONResponse(data, status_code=status, media_type="application/scim+json", headers=headers)

@app.exception_handler(SCIMError)
async def error_handler(request, exc):
    result = {"schemas": [MSG+"Error"], "status": str(exc.status), "detail": exc.detail}
    if exc.kind:
        result["scimType"] = exc.kind
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
    return response(result, exc.status, headers)

def auth(request: Request):
    token = os.environ.get("SCIM_BEARER_TOKEN", "")
    if len(token) < 32:
        raise SCIMError(503, "SCIM credential is not configured")
    actual = request.headers.get("Authorization", "")
    if not hmac.compare_digest(actual.encode(), ("Bearer "+token).encode()):
        raise SCIMError(401, "Invalid or missing bearer credential")

@contextmanager
def db():
    con = sqlite3.connect(os.environ.get("SCIM_DB", "scim_users.db"), timeout=10)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, data TEXT NOT NULL)")
        yield con
        con.commit()
    finally:
        con.close()

def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def location(request, uid):
    base = os.environ.get("SCIM_PUBLIC_BASE_URL", "").rstrip("/") or str(request.base_url).rstrip("/") + BASE
    return base + "/Users/" + uid

def get(con, uid):
    row = con.execute("SELECT data FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        raise SCIMError(404, "User not found")
    return json.loads(row[0])

async def body(request):
    try:
        data = await request.json()
    except ValueError:
        raise SCIMError(400, "Invalid JSON", "invalidSyntax")
    if not isinstance(data, dict):
        raise SCIMError(400, "Expected JSON object", "invalidSyntax")
    return data

def make_user(data, uid, request, created=None, default_active=True):
    username = data.get("userName")
    if not isinstance(username, str) or not username.strip():
        raise SCIMError(400, "userName is required", "invalidValue")
    result = {k: copy.deepcopy(v) for k,v in data.items() if k in FIELDS}
    result["active"] = result.get("active", default_active)
    if not isinstance(result["active"], bool):
        raise SCIMError(400, "active must be boolean", "invalidValue")
    result["schemas"] = [CORE] + ([ENTERPRISE] if ENTERPRISE in result else [])
    result["id"] = uid
    result["meta"] = {"resourceType": "User", "created": created or now(),
                      "lastModified": now(), "location": location(request, uid)}
    return result

def save(con, user, insert=False):
    try:
        values = (user["userName"].casefold(), json.dumps(user), user["id"])
        if insert:
            con.execute("INSERT INTO users(username,data,id) VALUES(?,?,?)", values)
        else:
            con.execute("UPDATE users SET username=?,data=? WHERE id=?", values)
    except sqlite3.IntegrityError:
        raise SCIMError(409, "userName already exists", "uniqueness")

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get(BASE+"/Users", dependencies=[Depends(auth)])
def list_users(request: Request):
    params = request.query_params
    try:
        start = max(1, int(params.get("startIndex", 1)))
        count = min(200, max(0, int(params.get("count", 100))))
    except ValueError:
        raise SCIMError(400, "Invalid pagination", "invalidValue")
    where, args = "", ()
    if "filter" in params:
        match = re.fullmatch(r'userName\s+eq\s+("(?:[^"\\]|\\.)*")', params["filter"], re.I)
        if not match:
            raise SCIMError(400, "Only userName eq filter is supported", "invalidFilter")
        try:
            username = json.loads(match.group(1))
        except ValueError:
            raise SCIMError(400, "Invalid filter", "invalidFilter")
        where, args = " WHERE username=?", (username.casefold(),)
    with db() as con:
        total = con.execute("SELECT COUNT(*) FROM users"+where, args).fetchone()[0]
        rows = con.execute("SELECT data FROM users"+where+" ORDER BY id LIMIT ? OFFSET ?", (*args,count,start-1)).fetchall()
    users = [json.loads(row[0]) for row in rows]
    for user in users:
        user["meta"]["location"] = location(request, user["id"])
    return response({"schemas":[MSG+"ListResponse"], "totalResults":total,
                     "startIndex":start, "itemsPerPage":len(users), "Resources":users})

@app.post(BASE+"/Users", dependencies=[Depends(auth)])
async def create_user(request: Request):
    user = make_user(await body(request), str(uuid.uuid4()), request)
    with db() as con:
        save(con, user, True)
    return response(user, 201, {"Location":user["meta"]["location"]})

@app.get(BASE+"/Users/{uid}", dependencies=[Depends(auth)])
def get_user(uid: str, request: Request):
    with db() as con:
        user = get(con, uid)
    user["meta"]["location"] = location(request, uid)
    return response(user)

@app.put(BASE+"/Users/{uid}", dependencies=[Depends(auth)])
async def replace_user(uid: str, request: Request):
    data = await body(request)
    with db() as con:
        previous = get(con, uid)
        user = make_user(data, uid, request, previous["meta"]["created"], previous["active"])
        save(con, user)
    return response(user)

@app.patch(BASE+"/Users/{uid}", dependencies=[Depends(auth)])
async def patch_user(uid: str, request: Request):
    data = await body(request)
    ops = data.get("Operations")
    if not isinstance(ops, list) or not ops:
        raise SCIMError(400, "Operations array is required", "invalidSyntax")
    with db() as con:
        previous = get(con, uid)
        updated = copy.deepcopy(previous)
        for op in ops:
            if not isinstance(op, dict) or str(op.get("op","")).lower() != "replace":
                raise SCIMError(400, "Only replace PATCH is supported in this lab", "invalidSyntax")
            path, value = op.get("path"), op.get("value")
            if path is None and isinstance(value, dict) and set(value) <= FIELDS:
                updated.update(value)
            elif isinstance(path, str) and path in FIELDS:
                updated[path] = value
            elif path in ("name.givenName", "name.familyName"):
                if not isinstance(updated.get("name"), dict):
                    updated["name"] = {}
                updated["name"][path.split(".")[1]] = value
            else:
                raise SCIMError(400, "Unsupported PATCH path", "invalidPath")
        user = make_user(updated, uid, request, previous["meta"]["created"])
        save(con, user)
    return response(user)

@app.get(BASE+"/ServiceProviderConfig", dependencies=[Depends(auth)])
def config():
    return response({"schemas":["urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"],
                     "patch":{"supported":True}, "bulk":{"supported":False,"maxOperations":0,"maxPayloadSize":0},
                     "filter":{"supported":True,"maxResults":200}, "changePassword":{"supported":False},
                     "sort":{"supported":False},"etag":{"supported":False},
                     "authenticationSchemes":[{"type":"oauthbearertoken","name":"Bearer token","description":"Lab bearer token","primary":True}]})

# Group provisioning extension: additive migration, same SQLite database.
from fastapi.responses import Response

GROUP = "urn:ietf:params:scim:schemas:core:2.0:Group"

@contextmanager
def group_db(write=False):
    with db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS scim_groups (id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, data TEXT NOT NULL)")
        if write:
            con.execute("BEGIN IMMEDIATE")
        yield con

def group_location(request, gid):
    base = os.environ.get("SCIM_PUBLIC_BASE_URL", "").rstrip("/") or str(request.base_url).rstrip("/") + BASE
    return base + "/Groups/" + gid

def get_group(con, gid):
    row = con.execute("SELECT data FROM scim_groups WHERE id=?", (gid,)).fetchone()
    if not row:
        raise SCIMError(404, "Group not found")
    return json.loads(row[0])

def normalize_members(con, members, check_exists=True):
    if not isinstance(members, list):
        raise SCIMError(400, "members must be an array", "invalidValue")
    result = {}
    for member in members:
        if not isinstance(member, dict) or not isinstance(member.get("value"), str) or not member["value"]:
            raise SCIMError(400, "Each member needs a user ID", "invalidValue")
        uid = member["value"]
        if check_exists and not con.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone():
            raise SCIMError(400, "Group member must reference an existing SCIM user ID", "invalidValue")
        entry = {"value": uid}
        if isinstance(member.get("display"), str):
            entry["display"] = member["display"]
        result[uid] = entry
    return list(result.values())

def make_group(con, data, gid, request, created=None):
    name = data.get("displayName")
    if not isinstance(name, str) or not name.strip():
        raise SCIMError(400, "displayName is required", "invalidValue")
    result = {"schemas":[GROUP], "id":gid, "displayName":name,
              "members":normalize_members(con, data.get("members", [])),
              "meta":{"resourceType":"Group", "created":created or now(),
                      "lastModified":now(), "location":group_location(request, gid)}}
    if "externalId" in data:
        if not isinstance(data["externalId"], str):
            raise SCIMError(400, "externalId must be a string", "invalidValue")
        result["externalId"] = data["externalId"]
    return result

def save_group(con, group, insert=False):
    values = (group["displayName"].casefold(), json.dumps(group), group["id"])
    try:
        if insert:
            con.execute("INSERT INTO scim_groups(name,data,id) VALUES(?,?,?)", values)
        else:
            con.execute("UPDATE scim_groups SET name=?,data=? WHERE id=?", values)
    except sqlite3.IntegrityError:
        raise SCIMError(409, "displayName already exists", "uniqueness")

def group_view(request, group):
    group["meta"]["location"] = group_location(request, group["id"])
    # Okta can request excludedAttributes=members for group discovery/import.
    if "members" in {s.strip().lower() for s in request.query_params.get("excludedAttributes", "").split(",")}:
        group.pop("members", None)
    return group

@app.get(BASE+"/Groups", dependencies=[Depends(auth)])
def list_groups(request: Request):
    params = request.query_params
    try:
        start = max(1, int(params.get("startIndex", 1)))
        count = min(200, max(0, int(params.get("count", 100))))
    except ValueError:
        raise SCIMError(400, "Invalid pagination", "invalidValue")
    where, args = "", ()
    if "filter" in params:
        match = re.fullmatch(r'displayName\s+eq\s+("(?:[^"\\]|\\.)*")', params["filter"], re.I)
        if not match:
            raise SCIMError(400, "Only displayName eq filter is supported", "invalidFilter")
        try:
            name = json.loads(match.group(1))
        except ValueError:
            raise SCIMError(400, "Invalid filter", "invalidFilter")
        where, args = " WHERE name=?", (name.casefold(),)
    with group_db() as con:
        total = con.execute("SELECT COUNT(*) FROM scim_groups"+where, args).fetchone()[0]
        rows = con.execute("SELECT data FROM scim_groups"+where+" ORDER BY id LIMIT ? OFFSET ?", (*args,count,start-1)).fetchall()
    groups = [group_view(request, json.loads(row[0])) for row in rows]
    return response({"schemas":[MSG+"ListResponse"], "totalResults":total,
                     "startIndex":start, "itemsPerPage":len(groups), "Resources":groups})

@app.post(BASE+"/Groups", dependencies=[Depends(auth)])
async def create_group(request: Request):
    data = await body(request)
    with group_db(write=True) as con:
        group = make_group(con,data,str(uuid.uuid4()),request)
        save_group(con,group,True)
    return response(group,201,{"Location":group["meta"]["location"]})

@app.get(BASE+"/Groups/{gid}", dependencies=[Depends(auth)])
def read_group(gid: str, request: Request):
    with group_db() as con:
        group = get_group(con,gid)
    return response(group_view(request,group))

@app.put(BASE+"/Groups/{gid}", dependencies=[Depends(auth)])
async def replace_group(gid: str, request: Request):
    data = await body(request)
    with group_db(write=True) as con:
        old = get_group(con,gid)
        # PUT may omit members on a rename; preserve membership unless provided.
        data.setdefault("members",old["members"])
        if "externalId" in old:
            data.setdefault("externalId",old["externalId"])
        group = make_group(con,data,gid,request,old["meta"]["created"])
        save_group(con,group)
    return response(group)

@app.patch(BASE+"/Groups/{gid}", dependencies=[Depends(auth)])
async def patch_group(gid: str, request: Request):
    data = await body(request)
    ops = data.get("Operations")
    if not isinstance(ops,list) or not ops:
        raise SCIMError(400,"Operations array is required","invalidSyntax")
    with group_db(write=True) as con:
        old = get_group(con,gid)
        updated = copy.deepcopy(old)
        for op in ops:
            if not isinstance(op,dict):
                raise SCIMError(400,"Invalid operation","invalidSyntax")
            action = str(op.get("op","")).lower()
            path, value = op.get("path"), op.get("value")
            if path is not None and not isinstance(path,str):
                raise SCIMError(400,"Invalid path","invalidPath")
            key = path.lower() if path else None
            if key is None and action in ("add","replace") and isinstance(value,dict):
                # Okta includes read-only id in pathless rename operations.
                if "id" in value and value["id"] != gid:
                    raise SCIMError(400,"Group ID cannot change","mutability")
                if set(value)-{"id","displayName","members","externalId","schemas"}:
                    raise SCIMError(400,"Unsupported group attribute","invalidPath")
                for field in ("displayName","externalId"):
                    if field in value:
                        updated[field] = value[field]
                if "members" in value:
                    new = normalize_members(con,value["members"])
                    updated["members"] = normalize_members(con, updated["members"]+new) if action=="add" else new
            elif key in ("displayname","externalid") and action in ("add","replace"):
                updated["displayName" if key=="displayname" else "externalId"] = value
            elif key == "members":
                if action in ("add","replace"):
                    new = normalize_members(con,value)
                    updated["members"] = normalize_members(con,updated["members"]+new) if action=="add" else new
                elif action == "remove":
                    if value is None:
                        updated["members"] = []
                    else:
                        removed = {m["value"] for m in normalize_members(con,value,False)}
                        updated["members"] = [m for m in updated["members"] if m["value"] not in removed]
                else:
                    raise SCIMError(400,"Unsupported operation","invalidSyntax")
            elif path and action=="remove":
                match = re.fullmatch(r'members\[\s*value\s+eq\s+("(?:[^"\\]|\\.)*")\s*\]',path,re.I)
                if not match:
                    raise SCIMError(400,"Unsupported group PATCH path","invalidPath")
                try:
                    uid=json.loads(match.group(1))
                except ValueError:
                    raise SCIMError(400,"Invalid member filter","invalidPath")
                updated["members"] = [m for m in updated["members"] if m["value"]!=uid]
            else:
                raise SCIMError(400,"Unsupported group PATCH operation","invalidPath")
        group = make_group(con,updated,gid,request,old["meta"]["created"])
        save_group(con,group)
    return response(group)

@app.delete(BASE+"/Groups/{gid}", dependencies=[Depends(auth)])
def delete_group(gid: str):
    with group_db(write=True) as con:
        get_group(con,gid)
        con.execute("DELETE FROM scim_groups WHERE id=?",(gid,))
    return Response(status_code=204)
