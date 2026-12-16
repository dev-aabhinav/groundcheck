"""Write the API's OpenAPI schema to web/openapi.json.

    uv run python -m api.export_openapi

The web app generates its TypeScript types from this file
(`npm run gen:types` in web/), so the frontend and the API cannot silently
disagree about field names: a change to a Pydantic model changes this file,
tests/test_web_data.py fails until it is regenerated, and the CI web job
fails if the TypeScript types were not regenerated from it.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from api.main import app

OUT = Path(__file__).resolve().parents[1] / "web" / "openapi.json"


def render(schema: dict[str, Any]) -> str:
    # Sorted keys and a trailing newline: the same schema always gives the same bytes.
    return json.dumps(schema, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    OUT.write_text(render(app.openapi()))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
