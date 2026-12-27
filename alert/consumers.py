import logging

from django.conf import settings

from alert.consumer.consumers.consumer import LighthouseConsumer
from alert.pipeline import ApUptimePipeline
from alert.utils.structures import ApUptimeMappingCache, Wlc2ApUptimeInfo

logger = logging.getLogger(__name__)


class ApUptimeConsumer(LighthouseConsumer):
    def __init__(self, mapping_cache: ApUptimeMappingCache) -> None:
        super().__init__(
            queue_name=settings.AP_UPTIME_QUEUE,
            mq_config=settings.AP_UPTIME_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )
        self.category_2_pipeline_mapping: dict[str, ApUptimePipeline | None] = {"unknown": None}
        self.mapping_cache = mapping_cache

    def do_parse(self, message: Wlc2ApUptimeInfo) -> Wlc2ApUptimeInfo:
        return message

    def _on_message(self, message: Wlc2ApUptimeInfo) -> None:  # type: ignore[override]
        logger.info(f"[verify ap down alert]received msg from lh-ap-uptime: {message}")
        ap_uptime_info = self.do_parse(message)
        category = ap_uptime_info.get("category", "unknown")
        if pipeline := self.category_2_pipeline_mapping.get(category):
            pipeline.run(ap_uptime_info)
        else:
            logger.error(f"[ApUptimeConsumer] info belong to category: {category}, " f"does not match any pipeline!")

    def install_pipeline(self, category: str, new_pipeline: ApUptimePipeline) -> None:
        new_pipeline.load_mapping_cache(self.mapping_cache)
        self.category_2_pipeline_mapping[category] = new_pipeline
        logger.info(f"ApUptimeConsumer install pipelined for category: {category}")
