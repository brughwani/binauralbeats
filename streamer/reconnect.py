import time
import logging
from typing import Callable

logger = logging.getLogger("reconnect")


class StreamSupervisor:
    """
    24/7 Watchdog and Auto-Reconnect Supervisor.
    Monitors FFmpeg pipe health and restarts the broadcast upon connection drops.
    """

    def __init__(self, max_retries: int = 100, base_delay_sec: float = 3.0, max_delay_sec: float = 30.0):
        self.max_retries = max_retries
        self.base_delay = base_delay_sec
        self.max_delay = max_delay_sec
        self.retry_count = 0

    def handle_disconnect(self, on_reconnect_callback: Callable):
        self.retry_count += 1
        if self.retry_count > self.max_retries:
            logger.critical(f"Max reconnection attempts ({self.max_retries}) exceeded. Aborting.")
            raise RuntimeError("Maximum stream reconnection attempts reached.")

        delay = min(self.base_delay * (1.5 ** (self.retry_count - 1)), self.max_delay)
        logger.warning(
            f"Stream disconnected! Initiating recovery attempt {self.retry_count}/{self.max_retries} "
            f"in {delay:.1f} seconds..."
        )
        time.sleep(delay)

        try:
            on_reconnect_callback()
            logger.info("Successfully reconnected live broadcast stream to YouTube!")
            self.retry_count = 0  # Reset counter on success
        except Exception as e:
            logger.error(f"Reconnect attempt {self.retry_count} failed: {e}")

    def reset(self):
        self.retry_count = 0
