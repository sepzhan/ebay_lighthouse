import logging

from django.conf import settings

from alert.consumer.consumers.consumer import LighthouseConsumer
from network.pipeline import (
    ApControllerRelationPipeline,
    ApLivenessResultPipeline,
    ApSwitchRelationPipeline,
)
from network.utils.structures import ApControllerInfo, ApLivenessResult, ApSwitchInfo

logger = logging.getLogger(__name__)


class DeviceInfoConsumer(LighthouseConsumer):
    def __init__(self) -> None:
        super().__init__(
            queue_name=settings.DEVICE_INFO_QUEUE_NAME,
            mq_config=settings.DEVICE_INFO_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )
        self.category_2_pipeline_mapping: dict[str, ApSwitchRelationPipeline | ApControllerRelationPipeline | None] = {
            "unknown": None
        }

    def do_parse(self, message: ApSwitchInfo | ApControllerInfo) -> ApSwitchInfo | ApControllerInfo:
        return message

    def _on_message(self, message: ApSwitchInfo | ApControllerInfo) -> None:  # type: ignore[override]
        intf_info = self.do_parse(message)
        category = intf_info.get("category", "unknown")
        if pipeline := self.category_2_pipeline_mapping.get(category):
            pipeline.run(intf_info)
        else:
            logger.error(f"[DeviceInfoConsumer] info belong to category: {category}, " f"does not match any pipeline!")

    def install_pipeline(
        self, category: str, new_pipeline: ApSwitchRelationPipeline | ApControllerRelationPipeline
    ) -> None:
        self.category_2_pipeline_mapping[category] = new_pipeline
        logger.info(f"DeviceInfoConsumer install pipelined for category: {category}")


class LivenessConsumer(LighthouseConsumer):
    def __init__(self) -> None:
        super().__init__(
            queue_name=settings.LH_LIVENESS_RESULT_QUEUE,
            mq_config=settings.LH_LIVENESS_RESULT_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )
        self.category_2_pipeline_mapping: dict[str, ApLivenessResultPipeline | None] = {"unknown": None}

    def do_parse(self, message: ApLivenessResult) -> ApLivenessResult:
        return message

    def _on_message(self, message: ApLivenessResult) -> None:  # type: ignore[override]
        livenss_info = self.do_parse(message)
        category = livenss_info.get("category", "unknown")
        if pipeline := self.category_2_pipeline_mapping.get(category):
            pipeline.run(livenss_info)
        else:
            logger.error(f"[LivenessConsumer] info belong to category: {category}, " f"does not match any pipeline!")

    def install_pipeline(self, category: str, new_pipeline: ApLivenessResultPipeline) -> None:
        self.category_2_pipeline_mapping[category] = new_pipeline
        logger.info(f"LivenessConsumer install pipelined for category: {category}")


device_info_consumer = DeviceInfoConsumer()
device_info_consumer.install_pipeline("ap_switch_relation", ApSwitchRelationPipeline())
device_info_consumer.install_pipeline("ap_controller_relation", ApControllerRelationPipeline())

liveness_consumer = LivenessConsumer()
liveness_consumer.install_pipeline("ap", ApLivenessResultPipeline())
