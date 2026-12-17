from __future__ import annotations

import logging
import sys


def configure_logging() -> logging.Logger:
    """Configure structured, privacy-safe application logging.

    Never log raw resume contents, personal emails, phone numbers, or API keys.
    """
    logger = logging.getLogger("hiremind")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


logger = configure_logging()
