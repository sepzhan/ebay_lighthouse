import datetime
import json
import os
import sys
import time

from lighthouse.version import PROJECT_VERSION

start = time.time()
return_code = os.system(
    'celery inspect ping --timeout 20 -A lighthouse -d celery@$HOSTNAME')
if return_code != 0:
    exit(1)
log = {"asctime": datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S,%f'),
       "logname": "application-log",
       "k8s-application": os.environ.get("app_name"),
       "k8s-component": os.environ.get("component_name"),
       "k8s-environment": os.environ.get("env"),
       "k8s-node": os.environ.get("node_name"),
       "k8s-pod": os.environ.get("pod_name"),
       "k8s-namespace": os.environ.get("pod_namespace"),
       "levelname": "INFO",
       "msg": f"version: {PROJECT_VERSION}, livenessprobe OK, "
              f"time cost: {time.time() - start} Seconds"}
sys.stdout.write(json.dumps(log) + os.linesep)
