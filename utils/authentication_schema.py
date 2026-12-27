import typing

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class OAuthScheme(OpenApiAuthenticationExtension):  # type: ignore
    target_class = "drf_extension.auth.OauthAuthentication"
    name = "OAuth2"
    priority = -1

    @typing.no_type_check
    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }
