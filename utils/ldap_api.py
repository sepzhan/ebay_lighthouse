from __future__ import annotations

import logging
from typing import Literal

from gns_api.ldap_auth import LDAPAuth

logger = logging.getLogger(__name__)


class LDAPHandler:
    ldap_auth = LDAPAuth()

    @classmethod
    def connect(cls) -> None:
        cls.ldap_auth.ldap_connect()

    @classmethod
    def verify_user(cls, user: str) -> bool:
        result = cls.ldap_auth.is_user_exist(user)
        return result

    @classmethod
    def disconnect(cls) -> None:
        cls.ldap_auth.disconnect()

    def __enter__(self: LDAPHandler) -> LDAPHandler:
        self.connect()
        logger.info("connected to ldaps server successful.")
        return self

    def __exit__(self, exc_type: str, exc_val: str, exc_tb: str) -> Literal[False]:
        self.disconnect()
        return False
