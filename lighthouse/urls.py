"""lighthouse URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
import os

from django.conf import settings
from django.conf.urls import include, url
from django.http.response import JsonResponse
from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

import lighthouse.const
from common.views import check_incident_validation, get_cr_coordinator, trigger_task

urlpatterns = [
    url(
        rf"^{lighthouse.const.PROJECT_NAME}/api/v1/livenessprobe/?$",
        lambda x: JsonResponse({"status": "success", "app": "lighthouse"}),
    ),
    url(rf"^{lighthouse.const.PROJECT_NAME}/api/v1/network/", include("network.urls")),
    url(rf"^{lighthouse.const.PROJECT_NAME}/api/v1/alert/", include("alert.urls")),
    url(rf"^{lighthouse.const.PROJECT_NAME}/api/v1/net_tools/", include("net_tools.urls")),
    url(
        rf"^{lighthouse.const.PROJECT_NAME}/api/v1/check_incident_validation/(?P<incident_ticket_num>.+)/$",
        check_incident_validation,
    ),
    url(
        rf"^{lighthouse.const.PROJECT_NAME}/api/v1/get_cr_coordinator/(?P<cr_number>.+)/$",
        get_cr_coordinator,
    ),
]

if settings.OPEN_BACKDOOR:
    urlpatterns.append(url(rf"{lighthouse.const.PROJECT_NAME}/api/v1/trigger_task/?", trigger_task))

if settings.DEBUG:
    if os.environ.get("kv_env") == "development":
        urlpatterns.extend(
            [
                # dev schema file
                path("lighthouse/api/schema/", SpectacularAPIView.as_view(), name="schema"),
                # dev swagger UI
                path(
                    "lighthouse/schema/swagger-ui/",
                    SpectacularSwaggerView.as_view(url_name="schema"),
                    name="swagger-ui",
                ),
                path("lighthouse/schema/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
            ]
        )
    else:
        urlpatterns.extend(
            [
                # schema file
                path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
                # swagger UI
                path("schema/swagger-ui/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
                path("schema/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
            ]
        )
