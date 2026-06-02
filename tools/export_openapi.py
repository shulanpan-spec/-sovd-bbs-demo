"""
Export the SOVD Server's OpenAPI spec to bbs-sovd-api.yaml.
Run from the project root:
    python tools/export_openapi.py
"""

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))
from server.bbs_sovd_server import app  # noqa: E402

OUT = Path(__file__).parent.parent / "bbs-sovd-api.yaml"

schema = app.openapi()
with OUT.open("w", encoding="utf-8") as f:
    yaml.dump(schema, f, allow_unicode=True, sort_keys=False)

print(f"Exported → {OUT}")
print(f"  paths   : {len(schema['paths'])}")
print(f"  schemas : {len(schema.get('components', {}).get('schemas', {}))}")
