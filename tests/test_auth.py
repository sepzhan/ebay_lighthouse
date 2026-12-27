import json
import re
import time
from unittest.mock import patch

import responses
from django.conf import settings
from django.core.cache import BaseCache, caches
from django.test import TestCase
from drf_extension.auth import IsAuthorized, OauthAuthentication, OauthClient
from rest_framework.test import APIClient
from rest_framework.views import APIView


@patch.object(APIView, "authentication_classes", new=[OauthAuthentication])
@patch.object(APIView, "permission_classes", new=[IsAuthorized])
class AuthEnforcedCase(TestCase):
    cache: BaseCache
    cache_validator_prefix: str
    token: str

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.good_sso_body = {
            "active": True,
            "client_id": settings.PING_SSO_SETTINGS["client_id"],
            "exp": int(time.time() // 1) + 300,
        }
        cls.bad_sso_body = {"active": False}
        cls.token = "XXXXXXXXXX"
        cls.cache = caches[settings.PING_SSO_SETTINGS["token_cache"]]
        cls.cache_validator_prefix = settings.PING_SSO_SETTINGS["validation_cache_prefix"]

    def setUp(self) -> None:
        self.client = APIClient()
        self.cache.delete(f"{self.cache_validator_prefix}{self.token}")

    def tearDown(self) -> None:
        self.cache.delete(f"{self.cache_validator_prefix}{self.token}")

    def test_auth_alert(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/introspect.oauth2"), body=json.dumps(self.good_sso_body), status=200
            )
            resp = self.client.get("/lighthouse/api/v1/alert/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(self.cache.get(f"{self.cache_validator_prefix}{self.token}")["active"])
        self.assertEqual(
            self.cache.get(f"{self.cache_validator_prefix}{self.token}")["client_id"],
            settings.PING_SSO_SETTINGS["client_id"],
        )

    def test_auth_network(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/introspect.oauth2"), body=json.dumps(self.good_sso_body), status=200
            )
            resp = self.client.get("/lighthouse/api/v1/network/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(self.cache.get(f"{self.cache_validator_prefix}{self.token}")["active"])
        self.assertEqual(
            self.cache.get(f"{self.cache_validator_prefix}{self.token}")["client_id"],
            settings.PING_SSO_SETTINGS["client_id"],
        )

    def test_no_auth_alert(self):
        resp = self.client.get("/lighthouse/api/v1/alert/")
        self.assertEqual(resp.status_code, 401)

    def test_no_auth_network(self):
        resp = self.client.get("/lighthouse/api/v1/network/")
        self.assertEqual(resp.status_code, 401)

    def test_bad_auth_alert(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/introspect.oauth2"), body=json.dumps(self.bad_sso_body), status=200
            )
            resp = self.client.get("/lighthouse/api/v1/alert/")
        self.assertEqual(resp.status_code, 403)

    def test_bad_auth_network(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/introspect.oauth2"), body=json.dumps(self.bad_sso_body), status=200
            )
            resp = self.client.get("/lighthouse/api/v1/network/")
        self.assertEqual(resp.status_code, 403)

    def test_malformed_auth_alert(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer ")
        resp = self.client.get("/lighthouse/api/v1/alert/")
        self.assertEqual(resp.status_code, 401)

    def test_malformed_auth_network(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer ")
        resp = self.client.get("/lighthouse/api/v1/network/")
        self.assertEqual(resp.status_code, 401)

    def test_cached_token_alert(self):
        self.cache.set(f"{self.cache_validator_prefix}{self.token}", self.good_sso_body, timeout=10)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with patch("requests.post") as mock:
            mock.side_effect = ConnectionError()
            resp = self.client.get("/lighthouse/api/v1/alert/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(self.cache.get(f"{self.cache_validator_prefix}{self.token}")["active"])
        self.assertEqual(
            self.cache.get(f"{self.cache_validator_prefix}{self.token}")["client_id"],
            settings.PING_SSO_SETTINGS["client_id"],
        )

    def test_cached_token_network(self):
        self.cache.set(f"{self.cache_validator_prefix}{self.token}", self.good_sso_body, timeout=10)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with patch("requests.post") as mock:
            mock.side_effect = ConnectionError()
            resp = self.client.get("/lighthouse/api/v1/network/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(self.cache.get(f"{self.cache_validator_prefix}{self.token}")["active"])
        self.assertEqual(
            self.cache.get(f"{self.cache_validator_prefix}{self.token}")["client_id"],
            settings.PING_SSO_SETTINGS["client_id"],
        )

    def test_cached_token_expired_alert(self):
        self.cache.set(f"{self.cache_validator_prefix}{self.token}", self.good_sso_body, timeout=0)
        time.sleep(0.001)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/introspect.oauth2"), body=json.dumps(self.good_sso_body), status=200
            )
            resp = self.client.get("/lighthouse/api/v1/alert/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(self.cache.get(f"{self.cache_validator_prefix}{self.token}")["active"])
        self.assertEqual(
            self.cache.get(f"{self.cache_validator_prefix}{self.token}")["client_id"],
            settings.PING_SSO_SETTINGS["client_id"],
        )

    def test_cached_token_expired_network(self):
        self.cache.set(f"{self.cache_validator_prefix}{self.token}", self.good_sso_body, timeout=0)
        time.sleep(0.001)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/introspect.oauth2"), body=json.dumps(self.good_sso_body), status=200
            )
            resp = self.client.get("/lighthouse/api/v1/network/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(self.cache.get(f"{self.cache_validator_prefix}{self.token}")["active"])
        self.assertEqual(
            self.cache.get(f"{self.cache_validator_prefix}{self.token}")["client_id"],
            settings.PING_SSO_SETTINGS["client_id"],
        )


class AuthClientCase(TestCase):
    cache: BaseCache
    cache_client_prefix: str
    client_id: str

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.client_id = settings.PING_SSO_SETTINGS["client_id"]
        cls.token = "XXXXXXXXXX"
        cls.sso_token_body_good = {"access_token": cls.token, "token_type": "Bearer", "expires_in": 3599}
        cls.sso_token_body_bad = {
            "error_description": "Invalid client or client credentials.",
            "error": "invalid_client",
        }
        cls.cache = caches[settings.PING_SSO_SETTINGS["token_cache"]]
        cls.cache_client_prefix = settings.PING_SSO_SETTINGS["client_cache_prefix"]

    def setUp(self) -> None:
        self.cache.delete(f"{self.cache_client_prefix}{self.client_id}")

    def tearDown(self) -> None:
        self.cache.delete(f"{self.cache_client_prefix}{self.client_id}")

    def test_get_new_access_token(self):
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/token.oauth2"), body=json.dumps(self.sso_token_body_good), status=200
            )
            access_token = OauthClient().get_access_token()
        self.assertEqual(access_token, self.token)

    def test_get_cached_access_token(self):
        self.cache.set(f"{self.cache_client_prefix}{self.client_id}", self.sso_token_body_good, timeout=10)
        with patch("requests.post") as mock:
            mock.side_effect = ConnectionError()
            access_token = OauthClient().get_access_token()
        self.assertEqual(access_token, self.token)

    def test_cached_access_token_expired(self):
        self.cache.set(f"{self.cache_client_prefix}{self.client_id}", self.sso_token_body_good, timeout=0)
        time.sleep(0.001)
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST, re.compile(".*/as/token.oauth2"), body=json.dumps(self.sso_token_body_good), status=200
            )
            access_token = OauthClient().get_access_token()
        self.assertEqual(access_token, self.token)
