import logging

logger = logging.getLogger(__name__)


class RegionCanNotReach(Exception):
    def __init__(self, err_details: str):
        self.message = f"Failed to collect data from Airwave server of this region, " f"detail: {err_details}"
        super().__init__(self.message)


class NotAllowFInUpdateDevice(Exception):
    def __init__(self, err_details: str):
        self.message = f"Doesn't support F operation in update for the Device Objects! detail: {err_details}"
        super().__init__(self.message)
