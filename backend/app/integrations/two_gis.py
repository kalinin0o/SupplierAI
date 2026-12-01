"""Official 2GIS Places API. One call per page, no pagination or automatic retries."""
import json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import monotonic
from typing import Literal

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationError, field_validator, model_validator

API_URL = "https://catalog.api.2gis.com/3.0/items"
MOSCOW_CITY_ID = "4504222397630173"
PAGE_SIZE = 10
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
BASE_FIELDS = "items.rubrics,items.full_address_name"


class TwoGISError(Exception):
    def __init__(self, code: str, message: str, status: int = 503, retry_after: int | None = None,
                 allow_contact_fallback: bool = False):
        super().__init__(message)
        self.code, self.message, self.status, self.retry_after = code, message, status, retry_after
        self.allow_contact_fallback = allow_contact_fallback


class Rubric(BaseModel):
    name: str


class Contact(BaseModel):
    type: str
    value: str | None = None
    text: str | None = None
    url: str | None = None


class ContactGroup(BaseModel):
    contacts: list[Contact] = Field(default_factory=list)

    @field_validator("contacts", mode="before")
    @classmethod
    def nullable_contacts(cls, value):
        return [] if value is None else value


class TwoGISItem(BaseModel):
    id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=1000)
    type: Literal["branch"]
    address_name: str | None = None
    full_address_name: str | None = None
    rubrics: list[Rubric] = Field(default_factory=list)
    contact_groups: list[ContactGroup] = Field(default_factory=list)

    @field_validator("rubrics", "contact_groups", mode="before")
    @classmethod
    def nullable_lists(cls, value):
        return [] if value is None else value


class TwoGISPage(BaseModel):
    items: list[TwoGISItem] = Field(max_length=PAGE_SIZE)
    total: int = Field(ge=0)

    @model_validator(mode="after")
    def consistent_total(self):
        if self.total < len(self.items):
            raise ValueError("Invalid source total")
        return self


class MetaError(BaseModel):
    type: str | None = None


class Meta(BaseModel):
    code: int = Field(strict=True)
    error: MetaError | None = None


def retry_seconds(value: str | None) -> int:
    try:
        return max(1, min(86400, int(value or "30")))
    except ValueError:
        try:
            target = parsedate_to_datetime(value or "")
            return max(1, min(86400, int((target - datetime.now(timezone.utc)).total_seconds())))
        except (ValueError, TypeError, OverflowError):
            return 30


class TwoGISAdapter:
    def __init__(self, client: httpx.AsyncClient, api_key: SecretStr):
        self.client, self._api_key = client, api_key
        self.include_contacts = True
        self._retry_at = 0.0

    def check_status(self, code: int, retry_after: str | None = None) -> None:
        if code in {401, 403}:
            raise TwoGISError("two_gis_access_denied", "2ГИС отклонил ключ или доступ к полям. Проверьте подписку Places API и разрешения ключа.",
                             allow_contact_fallback=code == 403)
        if code == 429:
            seconds = retry_seconds(retry_after)
            self._retry_at = monotonic() + seconds
            raise TwoGISError("two_gis_rate_limited", f"Лимит 2ГИС исчерпан. Повторите через {seconds} с.", 429, seconds)
        if code in {408, 504}:
            raise TwoGISError("two_gis_timeout", "2ГИС не успел ответить. Попробуйте позже.", 504)
        if code >= 500:
            raise TwoGISError("two_gis_unavailable", "2ГИС временно недоступен. Попробуйте позже.")
        if code != 200:
            raise TwoGISError("two_gis_bad_response", "2ГИС отклонил запрос. Проверьте параметры доступа на backend.", 502)

    async def search(self, query: str) -> TwoGISPage:
        key = self._api_key.get_secret_value().strip()
        if not key:
            raise TwoGISError("two_gis_not_configured", "Поиск 2ГИС не настроен: добавьте 2GIS_API_KEY в окружение backend.")
        if monotonic() < self._retry_at:
            seconds = max(1, int(self._retry_at - monotonic()) + 1)
            raise TwoGISError("two_gis_rate_limited", f"Повторите поиск 2ГИС через {seconds} с.", 429, seconds)
        fields = BASE_FIELDS + (",items.contact_groups" if self.include_contacts else "")
        try:
            async with self.client.stream("GET", API_URL, params={
                "q": query, "city_id": MOSCOW_CITY_ID, "type": "branch", "key": key,
                "page": 1, "page_size": PAGE_SIZE, "fields": fields, "locale": "ru_RU",
            }, headers={"Accept": "application/json"}) as response:
                self.check_status(response.status_code, response.headers.get("Retry-After"))
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_RESPONSE_BYTES:
                        raise TwoGISError("two_gis_bad_response", "Ответ 2ГИС превысил допустимый размер.", 502)
                payload = json.loads(content)
                meta = Meta.model_validate(payload["meta"])
                if meta.code == 404 and meta.error and meta.error.type == "itemNotFound":
                    return TwoGISPage(items=[], total=0)
                self.check_status(meta.code, response.headers.get("Retry-After"))
                # Missing result is an invalid response, not an empty successful catalogue.
                return TwoGISPage.model_validate(payload["result"])
        except httpx.TimeoutException:
            raise TwoGISError("two_gis_timeout", "Превышено время ожидания 2ГИС. Попробуйте позже.", 504) from None
        except httpx.RequestError:
            raise TwoGISError("two_gis_unavailable", "Не удалось связаться с 2ГИС. Попробуйте позже.") from None
        except (ValidationError, ValueError, UnicodeError, KeyError, TypeError):
            raise TwoGISError("two_gis_bad_response", "2ГИС вернул некорректные данные. Попробуйте позже.", 502) from None
