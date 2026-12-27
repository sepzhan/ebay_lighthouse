import json
import os
from typing import Any

import lighthouse.const
from utils.structure import LighthouseFlowDict

DEBUG = True

OPEN_BACKDOOR = True

with open(f"/app/lighthouse/vault/{os.environ['kv_env']}/config/config.json", "r") as f:
    KEY_VAULTS = json.load(f)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": "lighthouse",
        "USER": "lighthouse",
        "PASSWORD": KEY_VAULTS["lighthouse-db-password"],
        "HOST": "lvs-gnsdb-101.corp.ebay.com",
        "PORT": "3306",
        "CONN_MAX_AGE": 3600,
    },
}

ALERT_CONSUMER_MQ_CONFIG = {
    "host": "lvs-gnsmq-101.corp.ebay.com",
    "port": 5672,
    "user": "lighthouse",
    "pwd": KEY_VAULTS["lighthouse-mq-password"],
    "vhost": "/lighthouse",
}
LH_LIVENESS_RESULT_MQ_CONFIG = EVENT_FROM_LIGHTHOUSE_MQ_CONFIG = ALERT_CONSUMER_MQ_CONFIG

FLOW_EVENT_RESULT_MQ_CONFIG = {
    "host": "lvs-gnsmq-101.corp.ebay.com",
    "port": 5672,
    "user": "lighthouse",
    "pwd": KEY_VAULTS["lighthouse-mq-password"],
    "vhost": "/lighthouse_flow",
}
AP_UPTIME_MQ_CONFIG = (
    ENDPOINT_OWNER_SEARCH_MQ_CONFIG
) = WORKFLOW_EVENT_MQ_CONFIG = DEVICE_INFO_MQ_CONFIG = QUICK_MAC_SEARCH_MQ_CONFIG = FLOW_EVENT_RESULT_MQ_CONFIG

# Celery settings
CELERY_BROKER_URL = f'amqp://lighthouse:{KEY_VAULTS["lighthouse-mq-password"]}@lvs-gnsmq-101.corp.ebay.com//celery'

LIGHTHOUSE_FLOW: LighthouseFlowDict = {
    "host": "https://svc-gns-lighthouse-flow-p8000.gns-dev1:8000",
    "path": {
        "flow-run": "/lighthouse_flow/api/v1/flow/flow-run/",
        "event_type": "/lighthouse_flow/api/v1/flow/flow-template/event_type/",
    },
}

INVENTORY_HOST = "https://svc-gns-lighthouse-svc-p8000.gns-dev1:8000"

AIRWAVE_USER = "_LH_Airwave_API"
AIRWAVE_PASSWD = KEY_VAULTS["lighthouse-airwave-password"]

template_conf = [
    {"name": "Lighthouse- Self Healing", "id": "AGGA49C8ECKI9AQH21G4QG46SQGHCG"},
    {"name": "Lighthouse - DevOps", "id": "AGGAQJAYF09TKAQ3UARPQ2VTUO5Y0T"},
]

GNS_API_SETTINGS = {
    "TOKEN_REDIS": {
        "host": "lvs-gnsdb-101.corp.ebay.com",
        "port": 6379,
        "db": 0,
    },
    "NET_BRAIN": {
        "host": "https://lvs-nbweq-001.corp.ebay.com",
        "user_name": "lighthouse",
        "password": KEY_VAULTS["netbrain-password"],
        "redis_lock_prefix": "lock",
        "redis_lock_key": "netbrain-lock",
        "redis_token_prefix": "token",
        "redis_token_key": "netbrain-token",
        "token_cache": "redis",
    },
    "NET_BRAIN_MONGODB": {
        "db_name": "ebay",
        "host": "lvs-nbdbs-001.corp.ebay.com",
        "port": 27017,
        "username": "api_read",
        "password": KEY_VAULTS["netbrain-mongo-db-password"],
        "authsource": "ebay",
    },
    "SMART_IT": {
        "host": "https://ebay-qa-restapi.onbmc.com",
        "search_cr_url": "https://ebay-qa-smartit.onbmc.com/smartit/app/#/search/",
        "user_name": "lighthouse_qa",
        "password": KEY_VAULTS["lighthouse-smartIT-password"],
        "redis_lock_prefix": None,
        "redis_lock_key": None,
        "redis_token_prefix": None,
        "redis_token_key": None,
        "token_cache": "redis",
        "timeout": 7,
        "group_id": "SGP000000004720",
        "templates": {
            "create_work_order": {
                "Template Name": "Lighthouse- Self Healing",
                "RequesterLoginID": "lighthouse_qa",
                "TemplateID": "IDGA49C8ECKI9AQH21H8QG46TUGHC9",
            },
            "create_incident_ticket": {
                "HPD_TemplateName": template_conf[1]["name"],
                "Login_ID": "lighthouse_qa",
                "First_Name": "Lighthouse",
                "Last_Name": "ITSM QA",
                "TemplateID": template_conf[1]["id"],
                "Status": "In Progress",
            },
            "create_incident_ticket_for_self_healing": {
                "HPD_TemplateName": template_conf[1]["name"],
                "Login_ID": "lighthouse_qa",
                "First_Name": "Lighthouse",
                "Last_Name": "ITSM QA",
                "TemplateID": template_conf[1]["id"],
                "Status": "In Progress",
            },
            "create_change_request_for_quick_allow_list": {
                "Requestor ID": "lighthouse_qa",
            },
        },
    },
    "slack": {
        "host": "https://slack.com",
        "post_slack_message": "/api/chat.postMessage",
        "token": KEY_VAULTS["slack-token"],
        "channels": {"netsec_console": "G013ES3E9EK", "devops_console": "G013ES3E9EK"},
    },
    "CLEAR_PASS": {
        "master_host": "https://lvs-clras-003.corp.ebay.com",
        "standby_host": "https://lvs-clras-003.corp.ebay.com",
        "client_secret_for_qal": "",
        "client_secret_for_tempdb": KEY_VAULTS["clearpass-password-for-tempdb"],
        "grant_type": "client_credentials",
        "timeout": None,
        "client_id_for_qal": "lh_endpoint",
        "client_id_for_tempdb": "tempdb",
        "redis_lock_prefix": None,
        "redis_lock_key": None,
        "redis_token_prefix": None,
        "redis_token_key": None,
        "token_cache": "redis",
        "trigger_coa_username": "lh_endpoint_api",
        "trigger_coa_password": "",
        "allow_list": "Vault-Allowlist",
        "allow_list_ticket": "Vault-Allowlist-Ticket",
        "allow_list_contact_dl": "Vault-Allowlist-ContactDL",
        "sync_endpoint_retry_times": 3,
        "sync_endpoint_delay_seconds": 1,
    },
    "LDAP": {
        "host": "ldaps://ldaps.corp.ebay.com",
        "port": 636,
        "username": KEY_VAULTS["ldap-username"],
        "password": KEY_VAULTS["ldap-password"],
        "search_scope": "",
        "search_filter": lambda x: f'(&(objectClass=user)(sAMAccountName={x["user"]}))',
        "base_dn": "ou=Accounts_User,dc=corp,dc=ebay,dc=com",
    },
    "ATOM": {
        "email_host": "atom.corp.ebay.com",
        "email_sender": "Lighthouse_NO_REPLY@ebay.com",
        "email_bcc": [
            KEY_VAULTS["atom-email-bcc"],
        ],
        "email_subject": "[DO_NOT_REPLY]GNS > Lighthouse > Forgot_to_set_maintain",
    },
    "IPAM": {
        "host": "https://gns-ipam.corp.ebay.com",
        "username": "_Ansible_READONLY",
        "password": KEY_VAULTS["ansible-readonly-password"],
    },
    "SNow": {
        "vip_host": "https://ebaysnowestest.ebaysnq.svc.130.tess.io",
        "host": "https://ebayinctest.service-now.com",
        "user_name": "u_sa_ebay_lighthouse",
        "password": KEY_VAULTS["snow-password"],
        "client_id": KEY_VAULTS["snow-client-id"],
        "client_secret": KEY_VAULTS["snow-client-secret"],
        "grant_type": "password",
        "redis_lock_prefix": None,
        "redis_lock_key": None,
        "redis_token_prefix": None,
        "redis_token_key": None,
        "token_cache": "redis",
        "timeout": None,
        "request_body_mapping": {
            "create_change_request": lambda x: {
                "source": "lighthouse",
                "table": "x_ebay_change_mgmt_import_change_api_data",
                "payload": {
                    "short_description": x["short_description"],
                    "category": "GNS DevTooling",
                    "type": "Maintenance",
                    "subtype": "Lighthouse",
                    "cis": ["lvs-clras-003.corp.ebay.com"],
                    "implementation_plan": x["implementation_plan"],
                    "verification_plan": x["verification_plan"],
                    "rollback_plan": x["rollback_plan"],
                    "business_justification": x["business_justification"],
                    "environment": "Production",
                    "assigned_group": "CNS DevAuth",
                    "requested_by": x["requested_by"],
                    "human_trigger": "true",
                    "status": x["status"],
                },
            },
            "create_change_request_general": lambda x: {
                "source": "lighthouse",
                "table": "x_ebay_change_mgmt_import_change_api_data",
                "payload": {
                    "short_description": x["short_description"],
                    "category": x["category"],
                    "type": x["type"],
                    "subtype": x["subtype"],
                    "cis": x["cis"],
                    "implementation_plan": x["implementation_plan"],
                    "verification_plan": x["verification_plan"],
                    "rollback_plan": x["rollback_plan"],
                    "business_justification": x["business_justification"],
                    "environment": x["environment"],
                    "assigned_group": x["assigned_group"],
                    "human_trigger": x["human_trigger"],
                    "status": x["status"],
                },
            },
            "update_change_request": lambda x: {
                "source": "lighthouse",
                "table": "x_ebay_change_mgmt_import_change_api_data",
                "payload": {"status": x["status"], "transactionid": x["transactionid"]},
            },
            "create_incident_ticket": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident",
                "payload": {
                    "short_description": x["short_description"],
                    "description": x["description"],
                    "state": x["state"],
                    "requester": x["requester"],
                    "reported_by": x["reported_by"],
                    "assignment_group": x["assignment_group"],
                    "assigned_to": x["assigned_to"],
                    "incident_class": x["incident_class"],
                    "category": x["category"],
                    "cat": x["cat"],
                    "type": x["type"],
                    "subtype": x["subtype"],
                    "cis": x["cis"],
                    "workstream": x["workstream"],
                },
            },
            "update_incident_ticket": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident",
                "payload": {
                    "state": x["state"],
                    "close_code": x["close_code"],
                    "close_notes": x["close_notes"],
                    "transactionid": x["transactionid"],
                },
            },
            "create_incident_task": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident_task",
                "payload": {
                    "incident": x["incident"],
                    "short_description": x["short_description"],
                    "description": x["description"],
                    "state": x["state"],
                    "notes": x["notes"],
                    "cis": x["cis"],
                    "itask_type": x["itask_type"],
                    "assignment_group": x["assignment_group"],
                    "category": x["category"],
                    "type": x["type"],
                    "subtype": x["subtype"],
                },
            },
            "update_incident_task": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident_task",
                "payload": {
                    "state": x["state"],
                    "notes": x["notes"],
                    "transactionid": x["transactionid"],
                },
            },
        },
    },
}

PING_SSO_SETTINGS = {
    "host": "https://ssoqa.corp.ebay.com",
    "introspect_endpoint": "/as/introspect.oauth2",
    "token_endpoint": "/as/token.oauth2",
    "client_id": "lighthouse-svc-dev",
    "client_secret": KEY_VAULTS["svc-ping-sso-client-secret"],
    "client_grant_type": "client_credentials",
    "client_cache_prefix": "sso:client:token:",
    "validation_client_id": "lighthouse-svc-dev-validation",
    "validation_client_secret": KEY_VAULTS["svc-ping-sso-validation-client-secret"],
    "validation_grant_type": "urn:pingidentity.com:oauth2:grant_type:validate_bearer",
    "validation_cache_prefix": "sso:validator:token:",
    "token_cache": "default",
}

RBAC_SETTINGS = {
    "host": "https://svc-gns-rbac-p8000.gns-dev1:8000",
    "permission_endpoint": "/user/{user_name}/permission",
    "rbac_permission_config": {
        "lighthouse-svc:write": [
            # 'network.views.DeviceViewSet',
            "*"
        ]
    },
    "permission_cache": "default",
    "client_permission_cache_prefix": "rbac:client:perm:",
    "client_permission_cache_expiration": 86400,
}

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": "redis://lvs-gnsdb-101.corp.ebay.com:6379/0",
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
        "KEY_PREFIX": lighthouse.const.PROJECT_NAME,
    }
}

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
    },
    "handlers": {
        "console": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
        "json": {"level": "INFO", "class": "logging.StreamHandler", "formatter": "json"},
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
            "handlers": ["json"],
        },
    },
}

# airwave settings
AIRWAVE_REGION_URI_MAP = {"apac": "lvs-gnsdb-101", "emea": "lvs-gnsdb-101", "amer": "lvs-gnsdb-101"}
AIRWAVE_DB_SERVER_USER = "cwang14-a"
AIRWAVE_DB_SERVER_PSSWORD = KEY_VAULTS["airwave-server-password"]
AIRWAVE_DB_UPDATE_CMD = """echo 'psql -U airwave airwave -c "update ap set planned_maintenance_mode = {is_maintain} where device_serial = \'{serial_number}\';"' >> /tmp/airwave_dev_test_log"""

# gns-ansible API
GNS_ANSIBLE_HOST = "https://lvs-gnsab-001.corp.ebay.com"

REST_FRAMEWORK = {
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "common.paginations.DefaultPagination",
}
# `if_test` for coverage test in jenkins
DJANGO_IF_TEST = os.environ.get("if_test") == "yes"
if not DJANGO_IF_TEST:
    REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] = [
        "drf_extension.auth.OauthAuthentication",
    ]
    REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] = (
        "drf_extension.auth.IsAuthorized",
        # "drf_extension.auth.IsRbacAuthorized",
    )
