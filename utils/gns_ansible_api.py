import json
import logging

import requests
from django.conf import settings
from django_redis import get_redis_connection
from rest_framework.exceptions import ValidationError

from network.models import Device, DeviceTag, Model
from network.serializers import DeviceSerializer
from network.utils.structures import DeviceDict
from utils.structure import ResponseData

logger = logging.getLogger(__name__)


class GnsAnsible:
    redis = get_redis_connection()

    def __init__(self) -> None:
        self.domain: str = settings.GNS_ANSIBLE_HOST

    def trigger_auto_retrieve_palo_alto(self, body: dict[str, str | None]) -> str | None:
        url = f"{self.domain}/gns_ansible/api/v1/simple/palo-alto/retrieve_base_info/"
        headers = {"Content-Type": "application/json"}
        response = requests.post(
            url, headers=headers, json=body, verify=False, timeout=settings.COMMON_REQUESTS_TIMEOUT
        )
        if response.ok:
            return response.json().get("task_id")

        logger.error(
            f"error posting message to gns_ansible\n"
            f"request url: {url}\n"
            f"request body: {body}\n"
            f"response: {response.content.decode()}"
        )
        response.raise_for_status()
        return None

    def get_task_result(self, task_id: str) -> ResponseData | None:
        url = f"{self.domain}/gns_ansible/api/v1/task/result/{task_id}/"
        response = requests.get(url, verify=False, timeout=settings.COMMON_REQUESTS_TIMEOUT)
        if response.ok:
            return response.json()

        logger.error(
            f"error getting message from gns_ansible\n"
            f"request url: {url}\n"
            f"request task: {task_id}\n"
            f"response: {response.content.decode()}"
        )
        response.raise_for_status()
        return None

    def handle_auto_retrieve_when_pending(
        self, response: ResponseData, hostname: str, task_id: str, tag: str | None = None
    ) -> None:
        data = json.dumps({"hostname": hostname, "tag": tag, "task_id": task_id})
        self.redis.rpush(settings.TASK_LIST_KEY, data)
        logger.info(
            f"device hostname: {hostname}, gns-ansible task: {task_id} is pending now, please wait a moment, details:\n"
            f"{response['state']}"
        )

    def handle_auto_retrieve_when_failure(
        self, response: ResponseData, hostname: str, task_id: str, tag: str | None = None
    ) -> None:
        new_task_id = self.trigger_auto_retrieve_palo_alto({"hostname": hostname, "tag": tag})
        data = json.dumps({"hostname": hostname, "tag": tag, "task_id": new_task_id})
        self.redis.rpush(settings.TASK_LIST_KEY, data)
        retry_count = json.loads(self.redis.get(f"retry_count:firewall:{hostname}").decode("UTF-8"))
        if retry_count < 22:
            self.redis.incr(f"retry_count:firewall:{hostname}")  # increment by 1
            logger.warning(
                f"device hostname: {hostname}, gns-ansible task: {task_id} is failure, details:\n"
                f"this is the {retry_count + 1} failure and has been tried {retry_count} times"
            )
        else:
            self.redis.rpop(settings.TASK_LIST_KEY)
            logger.error(
                f"device hostname: {hostname}, gns-ansible task: {task_id} is failure, details:\n"
                f"{response['traceback']}"
            )

    def handle_auto_retrieve_when_success(
        self, response: ResponseData, hostname: str, task_id: str, tag: str | None = None
    ) -> None:
        result = response["result"]
        assert result is not None
        device_model_obj = Model.objects.filter(pid=result["model"]).first()
        if not device_model_obj:
            device_model_obj = Model.objects.create(pid=result["model"], type=Model.DEVICE)
            logger.info(f"create a model: {result['model']}")
        old_device_obj = Device.objects.filter(name=hostname).first()
        assert old_device_obj is not None
        if result["serial"] == old_device_obj.serial_number:
            old_device_obj.mgmt_ip = result["ip-address"]
            old_device_obj.device_model = device_model_obj
            old_device_obj.serial_number = result["serial"]
            old_device_obj.firmware_version = result["sw-version"]
            old_device_obj.mgmt_mac = result["mac-address"]
            old_device_obj.save(
                update_fields=["mgmt_ip", "device_model", "serial_number", "firmware_version", "mgmt_mac"]
            )
            logger.info(
                f"device hostname: {hostname}, gns-ansible task: {task_id} has auto retrieve successfully, "
                f"operation: update device info, details:\n"
                f"mgmt_ip: {result['ip-address']}, "
                f"device_model: {device_model_obj.pid}, "
                f"serial_number: {result['serial']}, "
                f"firmware_version: {result['sw-version']}, "
                f"mgmt_mac: {result['mac-address']}"
            )
        else:
            old_device_obj.status = Device.DECOM
            old_device_obj.save(update_fields=["status"])
            logger.info(f"device: {hostname} has been decom, then a device with the same name will be created")
            serializer = DeviceSerializer(
                data=DeviceDict(
                    dev_class=old_device_obj.dev_class,
                    name=hostname,
                    mgmt_ip=result["ip-address"],
                    status=Device.PROD,
                    serial_number=result["serial"],
                    vendor=old_device_obj.vendor,
                    firmware_version=result["sw-version"],
                    mgmt_mac=result["mac-address"],
                )
            )
            if not serializer.is_valid():
                raise ValidationError(
                    f"add device: {hostname}, serial_number: {result['serial']} failed, details:\n"
                    f"{serializer.errors}"
                )
            new_device_obj = serializer.save(
                location=old_device_obj.location, device_model=device_model_obj, licenses=old_device_obj.licenses
            )
            if tag_obj := DeviceTag.objects.filter(name=tag):
                assert new_device_obj is not None
                assert new_device_obj.tags is not None
                new_device_obj.tags.set(tag_obj)
            logger.info(
                f"device hostname: {hostname}, gns-ansible task: {task_id} has auto retrieve successfully, "
                f"operation: create new device, details:\n"
                f"mgmt_ip: {result['ip-address']}, "
                f"device_model: {device_model_obj.pid}, "
                f"serial_number: {result['serial']}, "
                f"firmware_version: {result['sw-version']}, "
                f"mgmt_mac: {result['mac-address']}"
            )
