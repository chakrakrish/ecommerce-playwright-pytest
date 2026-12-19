"""Central logger. Output format and the log file are configured in pytest.ini
(log_cli / log_file), so every module only needs get_logger(__name__)."""
import logging


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"ecom.{name}")
