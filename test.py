import os
import httpx
from dotenv import load_dotenv

load_dotenv()

params = {
    "key": os.getenv("2GIS_API_KEY"),
    "id": "4504127910617069",
    "fields": "items.contact_groups,items.rubrics",
}

response = httpx.get(
    "https://catalog.api.2gis.com/3.0/items/byid",
    params=params,
    timeout=20,
)

data = response.json()

print("HTTP:", response.status_code)
print("Result:", data.get("result"))