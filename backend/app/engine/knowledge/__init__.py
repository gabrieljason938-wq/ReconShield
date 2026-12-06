"""
Remediation Knowledge Base Loader (Phase P3).

Loads small-business and developer guidance for findings and checks.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional
import yaml

logger = logging.getLogger("reconshield.engine.knowledge")

_KNOWLEDGE_DIR = Path(__file__).parent
_KNOWLEDGE_CACHE: Dict[str, Dict[str, Any]] = {}


def load_all_guides() -> Dict[str, Dict[str, Any]]:
    """Loads all YAML knowledge guides into memory cache."""
    global _KNOWLEDGE_CACHE
    if _KNOWLEDGE_CACHE:
        return _KNOWLEDGE_CACHE

    loaded: Dict[str, Dict[str, Any]] = {}
    for yaml_file in _KNOWLEDGE_DIR.glob("*.yaml"):
        try:
            with open(yaml_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if data and isinstance(data, dict):
                    key = data.get("check_key") or yaml_file.stem
                    loaded[key] = data
        except Exception as exc:
            logger.warning(f"Failed to load knowledge guide {yaml_file}: {exc}")

    _KNOWLEDGE_CACHE = loaded
    return _KNOWLEDGE_CACHE


def get_remediation_guide(check_key: str) -> Optional[Dict[str, Any]]:
    """Retrieves a specific remediation guide by check key."""
    guides = load_all_guides()
    return guides.get(check_key)
