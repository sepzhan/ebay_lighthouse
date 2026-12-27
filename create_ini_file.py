# import os
#
# kv_env = os.environ['kv_env']
# https = "https = 0.0.0.0:8000,/app/lighthouse/vault/%(kv_env)/cert/ssl-cert-%(env).pem,/app/lighthouse/vault/%(kv_env)/cert/ssl-key-%(env).pem"
# if kv_env == 'local':
#     https = "https = 0.0.0.0:8000,foobar.crt,foobar.key"
#
# content = """[uwsgi]
# master = true
# workers = 2
# module = lighthouse.wsgi
# %(https)
# logger = default stdio
# log-route = default ^((?!\{).)*$
# log-encoder = json:default {"logname": "access-log", "k8s-application": "%(app_name)", "k8s-component": "%(component_name)", "k8s-environment": "%(env)", "k8s-node": "%(node_name)", "k8s-pod": "%(pod_name)", "k8s-namespace": "%(pod_namespace)", "levelname": "INFO", "asctime": "${strftime:%%d/%%m/%%Y %%H:%%M:%%S}", "source": "uwsgi", "msg": "${msg}"}  # pylint: disable=line-too-long
# logger = applogger stdio
# log-route = applogger {
# log-encoder = format:applogger ${msg}
# log-encoder = nl
# logger-req = stdio
# log-format = "address": "%(addr)", "host": "%(host)", "method": "%(method)", "uri": "%(uri)", "protocol": "%(proto)", "resp_status": %(status), "resp_time": %(secs)
# log-req-encoder = format {"logname": "access-log", "k8s-application": "%(app_name)", "k8s-component": "%(component_name)", "k8s-environment": "%(env)", "k8s-node": "%(node_name)", "k8s-pod": "%(pod_name)", "k8s-namespace": "%(pod_namespace)", "levelname": "INFO", "asctime": "${strftime:%%d/%%m/%%Y %%H:%%M:%%S}", "source": "uwsgi-req", ${msg}}  # pylint: disable=line-too-long
# log-req-encoder = nl
# """.replace(
#     '%(https)', https
# ).replace(
#     '%(kv_env)', kv_env
# ).replace(
#     '%(app_name)', os.environ.get('app_name', 'null')
# ).replace(
#     '%(component_name)', os.environ.get('component_name', 'null')
# ).replace(
#     '%(env)', os.environ.get('env', 'null')
# ).replace(
#     '%(node_name)', os.environ.get('node_name', 'null')
# ).replace(
#     '%(pod_name)', os.environ.get('pod_name', 'null')
# ).replace(
#     '%(pod_namespace)', os.environ.get('pod_namespace', 'null')
# )
# with open(os.path.join(os.getcwd(), 'uwsgi.ini'), "w") as f:
#     f.write(content)
