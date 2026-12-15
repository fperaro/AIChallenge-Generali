"""Lettura dei documenti Financial da file locali."""
import base64
import logging
from pathlib import Path

from nova_deluxe.mock.loader import MOCK_DATA_DIR

logger = logging.getLogger('nova_core_logger')

FINANCIAL_DOCUMENTS_DIR = MOCK_DATA_DIR / "financial" / "documents"


def get_file_base64_fun(type_file: str, bkt_filename: str) -> str:
    filepath = FINANCIAL_DOCUMENTS_DIR / type_file / bkt_filename
    logger.info(f"You are downloading {filepath}")
    return base64.b64encode(Path(filepath).read_bytes()).decode('utf-8')
