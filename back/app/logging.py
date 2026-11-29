"""Logging configuration for GEM backend."""
import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    """Configure basic structured application logging."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


logger = logging.getLogger("gem")
