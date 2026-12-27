import sys
import os
import datetime
import json
import time

from lighthouse.version import PROJECT_VERSION

file_path = './last_beat'
log = {"asctime": datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S,%f'),
       "logname": "application-log",
       "k8s-application": os.environ.get("app_name"),
       "k8s-component": os.environ.get("component_name"),
       "k8s-environment": os.environ.get("env"),
       "k8s-node": os.environ.get("node_name"),
       "k8s-pod": os.environ.get("pod_name"),
       "k8s-namespace": os.environ.get("pod_namespace"),
       "levelname": None,
       "msg": None}

try:
    with open(file_path) as f:
        last_beat = float(f.read())
except FileNotFoundError:
    log["levelname"] = "ERROR"
    log["msg"] = f"No such file or directory: '{file_path}'"
    sys.stdout.write(json.dumps(log) + os.linesep)
    exit(1)
except Exception:
    import traceback

    log["levelname"] = "ERROR"
    log["msg"] = traceback.format_exc()
    sys.stdout.write(json.dumps(log) + os.linesep)
    exit(1)

if time.time() - last_beat >= 180:
    err_msg = 'process is not active' + os.linesep
    log["levelname"] = "ERROR"
    log["msg"] = err_msg
    sys.stdout.write(json.dumps(log) + os.linesep)
    sys.stdout.write(err_msg + os.linesep)
    exit(1)

log["levelname"] = "INFO"
log["msg"] = f"version: {PROJECT_VERSION}, livenessprobe OK"
sys.stdout.write(json.dumps(log) + os.linesep)