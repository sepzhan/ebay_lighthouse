import os

kv_env = os.environ.get("kv_env", "local")
env = os.environ.get("env", "null")
app_name = os.environ.get("app_name", "null")
component_name = os.environ.get("component_name", "null")
node_name = os.environ.get("node_name", "null")
pod_name = os.environ.get("pod_name", "null")
pod_namespace = os.environ.get("pod_namespace", "null")

# Handling HTTPS certificate paths
if kv_env == "local":
    certfile = "foobar.crt"
    keyfile = "foobar.key"
else:
    certfile = f"/app/lighthouse/vault/{kv_env}/cert/ssl-cert-{env}.pem"
    keyfile = f"/app/lighthouse/vault/{kv_env}/cert/ssl-key-{env}.pem"

# Constructing the access_log_format string
access_log_parts = [
    '"logname": "access-log"',
    f'"k8s-application": "{app_name}"',
    f'"k8s-component": "{component_name}"',
    f'"k8s-environment": "{env}"',
    f'"k8s-node": "{node_name}"',
    f'"k8s-pod": "{pod_name}"',
    f'"k8s-namespace": "{pod_namespace}"',
    '"levelname": "INFO"',
    '"asctime": "%(t)s"',
    '"source": "gunicorn-req"',
    '"address": "%(h)s"',
    '"host": "%(host)s"',
    '"method": "%(m)s"',
    '"uri": "%(U)s%(q)s"',
    '"protocol": "%(H)s"',
    '"resp_status": %(s)s',
    '"resp_time": %(L)s',
]
access_log_format = "{" + ", ".join(access_log_parts) + "}"

# Generate Gunicorn configuration file content
config_content = f"""
import os

bind = "0.0.0.0:8000"
workers = 2
threads = 2
worker_class = "gthread"
certfile = "{certfile}"
keyfile = "{keyfile}"
accesslog = "-"
errorlog = "-"
access_log_format = '{access_log_format}'
"""

# Write the configuration to a file
with open(os.path.join(os.getcwd(), "gunicorn.conf.py"), "w") as f:
    f.write(config_content)
