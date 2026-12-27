import json
import os

import lighthouse.const
from utils.structure import LighthouseFlowDict

DEBUG = False

OPEN_BACKDOOR = True
with open(f"/app/lighthouse/vault/{os.environ['kv_env']}/config/config.json", "r") as f:
    KEY_VAULTS = json.load(f)

env_mapping = {
    "qa1": {
        "MYSQL_DB_NAME": "lighthouse",
        "CELERY_BROKER_DB": 0,
        "LIGHTHOUSE_FLOW_HOST": "https://svc-gns-lighthouse-flow-p8000.gns-qa1:8000",
        "INVENTORY_HOST": "https://svc-gns-lighthouse-svc-p8000.gns-qa1:8000",
        "REDIS_CACHE_DB": 0,
        "GNS_API_TOKEN_REDIS": 0,
        "RBAC_HOST": "https://svc-gns-rbac-p8000.gns-qa1:8000",
        "RABBITMQ_HOST": "lvs-gnsas-110.corp.ebay.com",
        "RABBITMQ_USER": "lighthouse",
        "RABBITMQ_PASSWORD": KEY_VAULTS["lighthouse-rabbitmq-password-qa1"],
        "RABBITMQ_VHOST": "/lighthouse_qa1",
    },
    "qa2": {
        "MYSQL_DB_NAME": "lighthouse_qa2",
        "CELERY_BROKER_DB": 0,
        "LIGHTHOUSE_FLOW_HOST": "https://svc-gns-lighthouse-flow-p8000.gns-qa2:8000",
        "INVENTORY_HOST": "https://svc-gns-lighthouse-svc-p8000.gns-qa2:8000",
        "REDIS_CACHE_DB": 0,
        "GNS_API_TOKEN_REDIS": 0,
        # "RBAC_HOST": "https://gnsrbacqa2.corpnet.ebay.com",
        "RBAC_HOST": "https://svc-gns-rbac-p8000.gns-qa2:8000",
        "RABBITMQ_HOST": "lvs-gnsas-110.corp.ebay.com",
        "RABBITMQ_USER": "lighthouse",
        "RABBITMQ_PASSWORD": KEY_VAULTS["lighthouse-rabbitmq-password-qa2"],
        "RABBITMQ_VHOST": "/lighthouse_qa2",
    },
}

current_env = os.environ["env"]
qa_config = env_mapping[current_env]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": qa_config["MYSQL_DB_NAME"],
        "USER": "lighthouse_user",
        "PASSWORD": KEY_VAULTS["db-password"],
        "HOST": "10.248.66.23",
        "PORT": "3306",
        "CONN_MAX_AGE": 3600,
    },
}

_redis_scheme = "rediss"
_redis_host = "mredis-gnslh-nonprod-westus.westus.redis.azure.net"
_redis_port = 10000
_redis_pw = KEY_VAULTS["redis-access-key"]
# alert consumer
ALERT_CONSUMER_MQ_CONFIG = {
    "host": qa_config["RABBITMQ_HOST"],
    "port": 5672,
    "user": "lighthouse",
    "pwd": qa_config["RABBITMQ_PASSWORD"],
    "vhost": qa_config["RABBITMQ_VHOST"],
}
AP_UPTIME_MQ_CONFIG = (
    LH_LIVENESS_RESULT_MQ_CONFIG
) = (
    DEVICE_INFO_MQ_CONFIG
) = (
    QUICK_MAC_SEARCH_MQ_CONFIG
) = (
    ENDPOINT_OWNER_SEARCH_MQ_CONFIG
) = FLOW_EVENT_RESULT_MQ_CONFIG = EVENT_FROM_LIGHTHOUSE_MQ_CONFIG = WORKFLOW_EVENT_MQ_CONFIG = ALERT_CONSUMER_MQ_CONFIG

# Celery settings
CELERY_BROKER_URL = (
    f'amqp://lighthouse:{qa_config["RABBITMQ_PASSWORD"]}@' f'{qa_config["RABBITMQ_HOST"]}//celery_{os.environ["env"]}'
)
# CELERY_RESULT_BACKEND = f'{_redis_scheme}://:{_redis_pw}@{_redis_host}:{_redis_port}/{qa_config["CELERY_BROKER_DB"]}'
# CELERY_REDIS_BACKEND_USE_SSL = {'ssl_cert_reqs': ssl.CERT_OPTIONAL}

LIGHTHOUSE_FLOW: LighthouseFlowDict = {
    "host": qa_config["LIGHTHOUSE_FLOW_HOST"],
    "path": {
        "flow-run": "/lighthouse_flow/api/v1/flow/flow-run/",
        "event_type": "/lighthouse_flow/api/v1/flow/flow-template/event_type/",
    },
}

INVENTORY_HOST = qa_config["INVENTORY_HOST"]

AIRWAVE_USER = "_LH_Airwave_API"
AIRWAVE_PASSWD = KEY_VAULTS["airwave-password"]

template_conf = [
    {"name": "Lighthouse- Self Healing", "id": "AGGA49C8ECKI9AQH21G4QG46SQGHCG"},
    {"name": "Lighthouse - DevOps", "id": "AGGAQJAYF09TKAQ3UARPQ2VTUO5Y0T"},
]

GNS_API_SETTINGS = {
    "TOKEN_REDIS": {
        "host": _redis_host,
        "port": _redis_port,
        "db": qa_config["GNS_API_TOKEN_REDIS"],
        "password": _redis_pw,
        "ssl": True,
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
        "password": KEY_VAULTS["smartIT-password"],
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
    "host": qa_config["RBAC_HOST"],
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
        "LOCATION": f'{_redis_scheme}://:{_redis_pw}@{_redis_host}:{_redis_port}/{qa_config["REDIS_CACHE_DB"]}',
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
        "KEY_PREFIX": lighthouse.const.PROJECT_NAME,
    }
}

# airwave settings
AIRWAVE_DB_SERVER_USER = "lhsync"
AIRWAVE_DB_SERVER_PSSWORD = KEY_VAULTS["airwave-server-password"]

# gns-ansible API
GNS_ANSIBLE_HOST = "https://lvs-gnsab-001.corp.ebay.com"
