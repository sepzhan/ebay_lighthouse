import csv
import json
import os
import re

from django.conf import settings
from django_redis import get_redis_connection

from net_tools.models import EndpointOwner

redis = get_redis_connection()


def endpoint_match(hostname: str) -> dict[str, str] | None:
    if not (rule_mapping := redis.hgetall(settings.ENDPOINT_LEGACY_TABLE_KEY)):
        rule_mapping = regex_complement()
    for pattern_key, pattern_val in rule_mapping.items():
        if isinstance(pattern_key, bytes) and isinstance(pattern_val, bytes):
            pattern_key = pattern_key.decode("UTF-8")
            pattern_val = pattern_val.decode("UTF-8")

        if re.match(pattern_key, hostname.split(".")[0]):
            owner_and_type = json.loads(pattern_val)
            endpoint_owner, endpoint_type = formatted_owner(owner_and_type[0]), owner_and_type[1]
            return {
                "endpoint_name": hostname,
                "endpoint_owner": endpoint_owner,
                "endpoint_type": endpoint_type,
                "platform": EndpointOwner.LEGACYTABLE,
            }
    return None


def regex_complement() -> dict[str, str]:
    rule_mapping = {}
    current_path = os.path.dirname(os.path.abspath(__file__))
    re_path = os.path.join(current_path, "../re.csv")
    with open(re_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            rule_mapping[row["re"]] = json.dumps([row["owner"], row["endpoint_type"]])
    redis.hmset(settings.ENDPOINT_LEGACY_TABLE_KEY, mapping=rule_mapping)
    return rule_mapping


def formatted_owner(text: str) -> str:
    _text = text.split(";")
    em = [f"{i}@ebay.com" for i in _text]
    return ";".join(em)
