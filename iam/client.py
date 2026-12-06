"""Small HTTP client: TLS, same-origin pagination, bounded GET retry, no secret logging."""
import json
import re
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlencode, urljoin

class ApiError(RuntimeError):
    def __init__(self, status, code=""):
        self.status = status
        self.code = code
        super().__init__(f"HTTP {status}" + (f" ({code})" if code else ""))

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class Client:
    def __init__(self, origin, authorization, opener=None, sleep=time.sleep):
        p = urlsplit(origin)
        if p.scheme != "https" or not p.hostname or p.username or p.password or p.path not in ("", "/") or p.query or p.fragment or p.port not in (None, 443):
            raise ValueError("Use an HTTPS organization origin only")
        if not authorization or not authorization.split(" ", 1)[-1].strip():
            raise ValueError("Missing API credential")
        self.origin = origin.rstrip("/")
        self.authorization = authorization
        self.opener = opener or build_opener(NoRedirect())
        self.sleep = sleep

    def _url(self, path):
        url = urljoin(self.origin + "/", path)
        p, expected = urlsplit(url), urlsplit(self.origin)
        if p.scheme != expected.scheme or p.netloc != expected.netloc or p.fragment:
            raise ValueError("Refusing cross-origin API request")
        return url

    def request(self, method, path, params=None, body=None):
        url = self._url(path)
        if params:
            url += ("&" if "?" in url else "?") + urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(4):
            req = Request(url, data=data, method=method, headers={
                "Authorization": self.authorization, "Accept": "application/json",
                "Content-Type": "application/json"})
            try:
                with self.opener.open(req, timeout=30) as response:
                    raw = response.read()
                    return (json.loads(raw) if raw else None), response.headers
            except HTTPError as error:
                try:
                    payload = json.loads(error.read())
                    if isinstance(payload, list):
                        payload = payload[0] if payload else {}
                    code = payload.get("errorCode", "") if isinstance(payload, dict) else ""
                    code = code if re.fullmatch(r"[A-Z0-9_]{1,80}", str(code)) else ""
                except (ValueError, TypeError):
                    code = ""
                if method == "GET" and error.code in (429, 500, 502, 503, 504) and attempt < 3:
                    delay = 2 ** attempt
                    try:
                        delay = max(delay, int(error.headers.get("Retry-After", delay)))
                        if error.code == 429 and error.headers.get("X-Rate-Limit-Reset"):
                            delay = max(delay, int(error.headers["X-Rate-Limit-Reset"]) - int(time.time()) + 1)
                    except (ValueError, TypeError):
                        pass
                    if delay > 60:
                        raise ApiError(error.code, code) from None
                    self.sleep(delay)
                    continue
                raise ApiError(error.code, code) from None
            except (URLError, TimeoutError):
                if method == "GET" and attempt < 3:
                    self.sleep(2 ** attempt)
                    continue
                raise RuntimeError("API transport failed; verify current state before retrying any write") from None

    def pages(self, path, params=None, max_pages=100):
        seen = set()
        for _ in range(max_pages):
            data, headers = self.request("GET", path, params=params)
            if not isinstance(data, list):
                raise RuntimeError("Expected a list response")
            yield from data
            params = None
            next_link = re.search(r'<([^>]+)>\s*;\s*rel="?next"?', headers.get("Link", ""))
            if not next_link:
                return
            path = next_link.group(1)
            if path in seen:
                raise RuntimeError("Repeated pagination cursor")
            seen.add(path)
        raise RuntimeError("Pagination limit exceeded")
