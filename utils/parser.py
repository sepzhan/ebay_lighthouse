from typing import TypedDict

import requests


class Cookies(TypedDict):
    name: str
    value: str | None
    domain: str
    path: str
    expires: int | None


def get_cookies_from_session(session: requests.Session) -> list[Cookies]:
    return [
        {"name": c.name, "value": c.value, "domain": c.domain, "path": c.path, "expires": c.expires}
        for c in session.cookies
    ]
