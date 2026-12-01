"""BaseApiClient: one place for HTTP concerns, so tests never call `requests` directly.

- shared requests.Session (connection reuse + default headers)
- automatic retry on 502/503/504 and connection errors (urllib3 Retry)
- per-request timeout from config
- logs every request/response with the elapsed time in ms
- returns an ApiResponse wrapper that also carries `elapsed_ms`
"""
import json
from dataclasses import dataclass
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from framework.logger import get_logger

log = get_logger("api")


@dataclass
class ApiResponse:
    status_code: int
    body: Any
    headers: dict
    elapsed_ms: float
    raw: requests.Response

    def json(self):
        return self.body


class BaseApiClient:
    def __init__(self, base_url: str, timeout: float = 10, retries: int = 2):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json", "Accept": "application/json"})
        retry = Retry(
            total=retries,
            backoff_factor=0.3,
            status_forcelist=(502, 503, 504),
            allowed_methods=frozenset(["GET", "PUT", "DELETE", "PATCH", "POST"]),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def set_token(self, token: str | None, scheme: str = "Bearer"):
        if token:
            self.session.headers["Authorization"] = f"{scheme} {token}"
        else:
            self.session.headers.pop("Authorization", None)

    def request(self, method: str, path: str, **kwargs) -> ApiResponse:
        url = f"{self.base_url}{path}"
        kwargs.setdefault("timeout", self.timeout)
        log.info("--> %s %s %s", method, url, _short(kwargs.get("json") or kwargs.get("params")))
        resp = self.session.request(method, url, **kwargs)
        elapsed_ms = resp.elapsed.total_seconds() * 1000
        try:
            body = resp.json() if resp.content else None
        except ValueError:
            body = resp.text
        log.info("<-- %s %s (%.0f ms) %s", resp.status_code, url, elapsed_ms, _short(body))
        return ApiResponse(resp.status_code, body, dict(resp.headers), elapsed_ms, resp)

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def put(self, path, **kw):
        return self.request("PUT", path, **kw)

    def patch(self, path, **kw):
        return self.request("PATCH", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)


def _short(obj, limit: int = 300) -> str:
    if obj is None:
        return ""
    text = obj if isinstance(obj, str) else json.dumps(obj, default=str)
    return text if len(text) <= limit else text[:limit] + "..."
