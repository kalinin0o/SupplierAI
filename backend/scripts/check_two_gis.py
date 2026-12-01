"""Explicit live check: at most three 2GIS requests, no catalogue persistence."""
import argparse
import asyncio
import json

import httpx

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.integrations.two_gis import TwoGISAdapter, TwoGISError
from app.schemas.supplier import Category
from app.services.supplier import SupplierService


async def main(category: Category) -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    async with httpx.AsyncClient(timeout=httpx.Timeout(settings.two_gis_timeout, connect=4), follow_redirects=False) as client:
        try:
            result = await SupplierService(TwoGISAdapter(client, settings.two_gis_api_key), limit=5).search(category)
        except TwoGISError as error:
            print(json.dumps({"status": error.status, "code": error.code, "message": error.message}, ensure_ascii=False))
            return 1
        print(result.model_dump_json(indent=2))
        return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", choices=[c.value for c in Category], default="grocery")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(Category(args.category))))
