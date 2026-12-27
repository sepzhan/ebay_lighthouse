"""
WSGI config for lighthouse project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/2.2/howto/deployment/wsgi/
"""
import os

import django_stubs_ext
django_stubs_ext.monkeypatch()

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'lighthouse.settings')

try:
    application = get_wsgi_application()
except Exception as e:
    import sys
    import json
    import datetime
    import traceback

    log = {"asctime": datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S,%f'),
           "logname": "application-log",
           "k8s-application": os.environ.get("app_name"),
           "k8s-component": os.environ.get("component_name"),
           "k8s-environment": os.environ.get("env"),
           "k8s-node": os.environ.get("node_name"),
           "k8s-pod": os.environ.get("pod_name"),
           "k8s-namespace": os.environ.get("pod_namespace"),
           "levelname": "ERROR",
           "msg": traceback.format_exc()}
    sys.stdout.write(json.dumps(log) + os.linesep)
    raise e
