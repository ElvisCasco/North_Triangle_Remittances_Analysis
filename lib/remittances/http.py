from __future__ import annotations

import requests

USER_AGENT = "Mozilla/5.0 (compatible; remittances-pipeline/1.0)"


def http_get(url: str, timeout: int = 45, **kwargs) -> requests.Response:
    headers = kwargs.pop("headers", {})
    headers.setdefault("User-Agent", USER_AGENT)
    return requests.get(url, timeout=timeout, headers=headers, **kwargs)
