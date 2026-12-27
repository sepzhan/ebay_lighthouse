import logging
import time

logger = logging.getLogger(__name__)


class Heartbeat:
    def __init__(self, beat_interval: int = 60, beat_file: str = "./last_beat"):
        self.beat_interval = beat_interval
        self.beat_file = beat_file
        self.last_beat_time = 0
        self._pulsate()

    @property
    def should_pulsate(self) -> bool:
        return time.time() - self.last_beat_time > 60

    def pulsate(self) -> None:
        if not self.should_pulsate:
            return
        self._pulsate()

    def _pulsate(self) -> None:
        with open("./last_beat", "w") as f:
            f.write(str(time.time()))
        self.last_beat_time = int(time.time())
        logger.info("heartbeat...")
