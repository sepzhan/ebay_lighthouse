import datetime
import json
import os
import sys

# Build paths inside the project like this: os.path.join(BASE_DIR, ...)
from .const import PROJECT_NAME

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/2.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = "*" * 50

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = False

OPEN_BACKDOOR = False

ALLOWED_HOSTS = ["*"]
CORS_ORIGIN_ALLOW_ALL = True
CORS_ALLOW_CREDENTIALS = True
SESSION_COOKIE_SAMESITE = None

# Application definition

INSTALLED_APPS = [
    # 'django.contrib.admin',
    "django.contrib.auth",
    "django.contrib.contenttypes",
    # 'django.contrib.sessions',
    # 'django.contrib.messages',
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "django_filters",
    "corsheaders",
    "django_mysql",
    "network.apps.NetworkConfig",
    "alert.apps.AlertConfig",
    "net_tools.apps.NetToolsConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # 'django.contrib.sessions.middleware.SessionMiddleware',
    "django.middleware.common.CommonMiddleware",
    # 'django.middleware.csrf.CsrfViewMiddleware',
    # 'django.contrib.auth.middleware.AuthenticationMiddleware',
    # 'django.contrib.messages.middleware.MessageMiddleware',
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "common.middleware.TraceLogMiddleware",
    "common.middleware.ThreadLocalUserMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

ROOT_URLCONF = "lighthouse.urls"

WSGI_APPLICATION = "lighthouse.wsgi.application"

# Database
# https://docs.djangoproject.com/en/2.2/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": "lighthouse",
        "USER": "root",
        "PASSWORD": "ebay123",
        "HOST": "127.0.0.1",
        "PORT": "3306",
    },
}

# Internationalization
# https://docs.djangoproject.com/en/2.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_L10N = True

USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/2.2/howto/static-files/

STATIC_URL = f"/{PROJECT_NAME}/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "static")

SPECTACULAR_SETTINGS = {
    "TITLE": "Lighthouse API",
    "DESCRIPTION": "Lighthouse",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

REST_FRAMEWORK = {
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "common.paginations.DefaultPagination",
}
# `if_test` for coverage test in jenkins
if os.environ.get("if_test") != "yes":
    REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] = [
        "drf_extension.auth.OauthAuthentication",
    ]
    REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] = (
        "drf_extension.auth.IsAuthorized",
        "drf_extension.auth.IsRbacAuthorized",
    )

# Celery settings
# CELERY_BROKER_URL = 'amqp://guest:guest@localhost'
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
# CELERY_RESULT_BACKEND = None  # not required
# CELERY_RESULT_SERIALIZER = 'json' # required if set CELERY_RESULT_BACKEND
CELERY_IGNORE_RESULT = True  # delete this line if set CELERY_RESULT_BACKEND

WIFI_SYNC_EMAIL_SEND_TAG = "[send email for Wifi devices decom]"
WLC_PEER_SYNC_EMAIL_SEND_TAG = "[sync WLC peer]"
NETWORK_EXPIRE_CHECK_EMAIL_SEND_TAG = "[send email for network device support time expire]"
FIREWALL_EXPIRE_CHECK_EMAIL_SEND_TAG = "[send email for firewall device support time expire]"
LOAD_BALANCER_EXPIRE_CHECK_EMAIL_SEND_TAG = "[send email for load balancer support time expire]"
WIFI_EXPIRE_CHECK_EMAIL_SEND_TAG = "[send email for wifi device support time expire]"
MODULE_EXPIRE_CHECK_EMAIL_SEND_TAG = "[send email for module support time expire]"

# Logging settings
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "simple": {
            "format": "{levelname} {asctime} {message}",
            "style": "{",
        },
        "json": {
            "format": "%(levelname)s %(asctime)s %(message)s",
            "()": "common.log_formatters.JSONFormatter",
        },
        "celery": {
            "format": "%(asctime)s %(levelname)s %(processName)s %(task_name)s %(task_id)s %(message)s",
            "()": "common.log_formatters.JSONFormatter",
        },
    },
    "handlers": {
        "console": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
        "json": {"level": "INFO", "class": "logging.StreamHandler", "formatter": "json"},
        "celery": {"level": "INFO", "class": "logging.StreamHandler", "formatter": "celery"},
    },
    "loggers": {
        "django": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "network": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "alert": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "net_tools": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "utils": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "common": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "gns_api": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "drf_extension": {
            "level": "INFO",
            "handlers": ["json"],
        },
        "celery": {
            "level": "INFO",
            "handlers": ["celery"],
        },
    },
}

# alert consumer
MQ_CLIENT_CLASS = "utils.mq.RetryRabbitMQClient"
# MQ_CLIENT_CLASS = 'utils.mq.AzureServiceBusMQClient'
# settings for rabbitMQ
ALERT_CONSUMER_MQ_CONFIG = {
    "host": "localhost",
    "port": 5672,
    "user": "lighthouse",
    "pwd": "********",
    "vhost": "/lighthouse",
}
LH_LIVENESS_RESULT_MQ_CONFIG = EVENT_FROM_LIGHTHOUSE_MQ_CONFIG = ALERT_CONSUMER_MQ_CONFIG
FLOW_EVENT_RESULT_MQ_CONFIG = {
    "host": "localhost",
    "port": 5672,
    "user": "lighthouse",
    "pwd": "********",
    "vhost": "/lighthouse_flow",
}
RETRY_EXCHANGE_NAME = "retry_exchange"
RETRY_QUEUE_NAME = "retry-queue"
ERROR_EXCHANGE_NAME = "error_exchange"
ERROR_QUEUE_NAME = "error-queue"
RETRY_TIMES = 3
RETRY_INTERVAL_SECONDS = 30

AP_UPTIME_MQ_CONFIG = (
    ENDPOINT_OWNER_SEARCH_MQ_CONFIG
) = WORKFLOW_EVENT_MQ_CONFIG = DEVICE_INFO_MQ_CONFIG = QUICK_MAC_SEARCH_MQ_CONFIG = FLOW_EVENT_RESULT_MQ_CONFIG

# settings for Azure Service Bus
# ALERT_CONSUMER_CONFIG = {
#     "connect_str": "*******"
# }
ALERT_QUEUE_NAME = "lh-alert"
FLOW_EVENT_RESULT_QUEUE = "flow-event-result"
LH_LIVENESS_RESULT_QUEUE = "lh-liveness-result"
EVENT_FROM_LIGHTHOUSE_QUEUE = "lh-event"
AP_UPTIME_QUEUE = "lh-ap-uptime"
AIRWAVE_PASSWD = "xxx"
FLOW_CERT_RENEWAL_QUEUE = "lh-workflow-event"

# quick mac search mq config
MAC_TABLE_QUEUE_NAME = "lh-mac-table"
INTERFACE_TABLE_QUEUE_NAME = "lh-interface-table"
MAC_LEN_LIMIT = 100

# endpoint search
ARP_TABLE_QUEUE_NAME = "lh-arp-table"
DEVICE_NAMES_LEN_LIMIT = 60
SYNC_ARP_TABLE_SINGLE_TASK_TIMEOUT = 60 * 30
ENDPOINT_LEGACY_TABLE_KEY = "endpoint_rule_mapping"

#
DEVICE_INFO_QUEUE_NAME = "lh-device-info"

# consume settings
EACH_QUEUE_CONSUME_TIMES = 5
MQ_CONSUME_INTERVAL_SECONDS = 0
MQ_RECONNECT_SECONDS = 1
INTERFACE_CONSUME_COUNT = 100
ENDPOINT_CONSUME_COUNT = 50

# NetBrain API
NB_MODULE_TABLES = ["PID_SN_Cisco_Junos", "PID_SN_Arista"]

EVENT_DISPATCHERS = [
    "alert.consumer.consumer_dispatchers.self_healing_flow_by_mq_dispatcher.FlowMqDispatcher",
    "alert.consumer.consumer_dispatchers.slack_alert_dispatcher.SlackDispatcher",
]

ALERT_HANDLERS = [
    "alert.consumer.consumer_handlers.alert_mute_handler.AlertMuteHandler",
    "alert.consumer.consumer_handlers.alert_severity_raise_handler.AlertSeverityRaiseHandler",
    "alert.consumer.consumer_handlers.alert_association_handler.AlertAssociationHandler",
]

ALERT_FILTERS = [
    "alert.consumer.consumer_filters.pre_device_filter.PreProdFilter",
    "alert.consumer.consumer_filters.operation_down_interface_filter.OperationDownInterfaceFilter",
    "alert.consumer.consumer_filters.lb_cert_alert_filter.LBCertFilter",
    "alert.consumer.consumer_filters.ap_down_filter.ApDownAlertFilter",
]

CONSUMERS = [
    "alert.consumer.consumers.alert_consumer.AlertConsumer",
    "alert.consumer.consumers.event_consumer.EventConsumer",
]

AIRWAVE_REGION_URI_MAP = {
    "apac": "sin-nms-2.corp.ebay.com",
    "emea": "ams-nms-1.corp.ebay.com",
    "amer": "lvs4-nms-5.corp.ebay.com",
}
AIRWAVE_MM = ["dub10-mm01", "lvs4-mm01", "ams0-mm01"]
AIRWAVE_DB_UPDATE_CMD = '''psql -U airwave airwave -c "update ap set planned_maintenance_mode = {is_maintain} where device_serial = \'{serial_number}\';"'''
AIRWAVE_RETRY_TIMES = 2
AIRWAVE_DELAY_SECONDS = 10

CACHE_TIMEOUT = 30
CACHE_MAXSIZE = 128
OPERATOR_NAME = "lighthouse"

TRACE_LOG_IGNORE_METHODS = ["GET"]
TRACE_MODELS = ["network.Device"]

# Inventory API
INVENTORY_HOST = "https://lighthousesvc.corp.ebay.com"
FETCH_DEVICE_URL = "/lighthouse/api/v1/network/device/"
FETCH_LOCATION_URL = "/lighthouse/api/v1/network/location/"

UNDISPATCH_TO_SELF_HEALING_DEVIC_TYPES = "SP Managed Router"
AP_DOWN_ALERT_TYPE = "HW Status:AP Down"
BGP_PEER_STATE_NOT_ESTABLISHED = "Routing:BGP Peer state not established"
OSPF_NEIGHBOR_STATUS_NOT_FULL = "Routing:OSPF neighbor Status not full"
UNVERIFIED_ALERT_TYPES = [AP_DOWN_ALERT_TYPE]
INTERFACE_ALERT_LIST = [
    "Interface:Interface Operation Down",
    "Interface:Interface Link Flapping",
    "Smoke-Ping-Alert",
    "Interface:Not Trunking",
    "Interface:Interface High Utilization",
    "HW Status:DOM Power not good",
    "Interface:Interface Admin Down",
    "Interface:Interface Packet Error Rate High",
    "Interface:Potential Dead Link",
    "Interface:Interface Error Disable",
    "Interface:Port Flap",
    "QoS-Drop-High",
]
IRREGULAR_EXTRA = ["bpduGuard"]

UNDISPATCH_TO_SLACK_ALERT_TYPES = [
    "HA:HA Status Changed",
    "Environment:Chassis power supply Failure",
    "Interface:Interface status changed",
]
SYNC_AP_SINGLE_TASK_TIMEOUT = 10 * 60
VERIFY_AP_DOWN_ALERT_SINGLE_TASK_TIMEOUT = 4 * 60 + 30
CHECK_DEVICE_LIVENESS_SINGLE_TASK_TIMEOUT = 5 * 60
UPDATE_CR_INFO_SINGLE_TASK_TIMEOUT = 5 * 60
COMMON_REQUESTS_TIMEOUT = 60
SYNC_NETBRAIN_MODULE_TABLE_REQUESTS_TIMEOUT = 600

QAPP_COLLECT_AP_LIVENESS = "Qapp-fetch-ap-liveness-from-wlc"

log = {
    "asctime": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S,%f"),
    "logname": "application-log",
    "k8s-application": os.environ.get("app_name"),
    "k8s-component": os.environ.get("component_name"),
    "k8s-environment": os.environ.get("env"),
    "k8s-node": os.environ.get("node_name"),
    "k8s-pod": os.environ.get("pod_name"),
    "k8s-namespace": os.environ.get("pod_namespace"),
    "levelname": "INFO",
}

MONGODB_CONFIG = {
    "db_name": "ebay",
    "host": "127.0.0.1",
    "port": 27017,
    "username": "xx",
    "password": "xx",
    "authsource": "ebay",
}

# suppression alerts expire time (days)
SUPPRESSION_ALERTS_EXPIRE = 14
# lighthouse history expire time (days)
LIGHTHOUSE_HISTORY_EXPIRE = 3 * 365

# gns-ansible API
GNS_ANSIBLE_HOST = "https://lvs-gnsab-001.corp.ebay.com"
TASK_LIST_KEY = "task_list"

# SNow incident ticket transaction_id & ticket number
SNOW_INCIDENT_TICKET_INFO = "incident_ticket_infos"
SNOW_INCIDENT_TICKET_TID_EVENT_INFO = "incident_ticket_tid_event_infos"

# email type for forgot to set maintain
NOTE_ROOT_CAUSE_SET_MAINTAIN_REMINDER_EMAIL = "note_root_cause_set_maintain_reminder_email"

AP_UPTIME_PREFIX = "AP_UPTIME"
AP_UPTIME_VERIFY_TIMEOUT = 6 * 60
CHECK_AP_UPTIME_QAPP_NAME = "Qapp-Check-AP-Uptime"

kv_env = os.environ.get("kv_env")
if kv_env == "development":
    log["msg"] = "load settings from dev_settings"
    sys.stdout.write(json.dumps(log) + os.linesep)
    from .dev_settings import *
elif kv_env == "qa":
    log["msg"] = "load settings from qa_settings"
    sys.stdout.write(json.dumps(log) + os.linesep)
    from .qa_settings import *
elif kv_env == "production":
    log["msg"] = "load settings from prd_settings"
    sys.stdout.write(json.dumps(log) + os.linesep)
    from .prd_settings import *
else:
    # load local_settings.py by default
    log["msg"] = "load settings from local"
    sys.stdout.write(json.dumps(log) + os.linesep)
    from .local_settings import *
