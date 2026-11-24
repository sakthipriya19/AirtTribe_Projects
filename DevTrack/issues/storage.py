"""Tiny JSON-file persistence layer used by the views."""
import json
from pathlib import Path

from django.conf import settings

ISSUES_FILE = 'issues.json'
REPORTERS_FILE = 'reporters.json'


def _path(filename):
    return Path(settings.DATA_DIR) / filename


def load(filename):
    """Return the list stored in `filename`, or [] if the file is missing or empty."""
    path = _path(filename)
    if not path.exists() or path.stat().st_size == 0:
        return []
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save(filename, records):
    with open(_path(filename), 'w', encoding='utf-8') as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def find_by_id(records, record_id):
    for record in records:
        if record['id'] == record_id:
            return record
    return None
