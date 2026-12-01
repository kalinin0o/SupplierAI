"""Search 2GIS branch cards; scores describe query fit, never stock or reliability."""
import asyncio
import re
from time import monotonic
from urllib.parse import quote, urlsplit, urlunsplit

from app.integrations.two_gis import TwoGISAdapter, TwoGISError, TwoGISItem
from app.schemas.supplier import Category, SupplierOut, SupplierSearchResponse

MAX_REQUESTS = 3
CATEGORY_TERMS = {Category.meat: 'мясо', Category.dairy: 'молочная продукция',
                  Category.produce: 'овощи и фрукты', Category.grocery: 'бакалея'}
CATEGORY_PATTERNS = {Category.meat: r'мяс|колбас|птиц', Category.dairy: r'молоч|молок|сыр(?!ь)|сливочн\w*\s+масл',
                     Category.produce: r'овощ|фрукт|плодоовощ', Category.grocery: r'бакале|круп|мук[аи]|макарон|зерн|сахар'}
FOOD = r'продукт|продовольств|мяс|колбас|молоч|молок|сыр(?!ь)|овощ|фрукт|бакале|круп|мук[аи]|зерн|макарон|сахар|супермаркет|гипермаркет'
WHOLESALE = r'оптов|мелкоопт|оптом|продуктов\w*\s+баз|продовольственн\w*\s+баз'
NON_FOOD = r'стройматериал|строительн|автозапчаст|автотовар|сантехник|одежд|обув|мебел'


def clean_website(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    if not re.match(r'^[a-z][a-z\d+.-]*:', value, re.I):
        value = 'https://' + value
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password or any(c.isspace() for c in value):
            return None
        parsed.port
        return urlunsplit(parsed)
    except ValueError:
        return None


def to_supplier(item: TwoGISItem, category: Category, query: str) -> SupplierOut | None:
    rubrics = list(dict.fromkeys(r.name.strip() for r in item.rubrics if r.name.strip()))
    rubric_text = ' '.join(rubrics).casefold()
    name = item.name.strip()
    combined = name.casefold() + ' ' + rubric_text
    if not name or re.search(r'молочн\w*\s+кухн|молочно[-\s]раздаточн', combined):
        return None
    food = bool(re.search(FOOD, combined))
    if re.search(NON_FOOD, combined) and not re.search(r'продукт|продовольств|мяс|молоч|овощ|фрукт|бакале', combined):
        return None
    wholesale_rubric = bool(re.search(WHOLESALE, rubric_text))
    wholesale_name = bool(re.search(WHOLESALE, name.casefold()))
    hypermarket = any(r.casefold() == 'гипермаркеты' for r in rubrics)
    if not food or not (wholesale_rubric or wholesale_name or hypermarket):
        return None
    # Plain grocery stores/restaurants are not admitted based on the query phrase alone.
    if wholesale_rubric:
        business_score = 55
        reason = '55 — оптовая торговля/продуктовая база подтверждена рубриками 2ГИС'
    elif wholesale_name:
        business_score = 45
        reason = '45 — оптовый формат/продуктовая база указан в названии 2ГИС'
    else:
        business_score = 35
        reason = '35 — рубрика «Гипермаркеты»; оптовые условия нужно уточнить'
    store_type = None
    if 'оптово-рознич' in combined:
        store_type = 'Оптово-розничная торговля продуктами'
    elif 'мелкоопт' in combined:
        store_type = 'Мелкооптовая торговля продуктами'
    elif re.search(WHOLESALE, combined):
        store_type = 'Продуктовая база' if re.search(r'баз', combined) else 'Оптовая торговля продуктами'
    elif hypermarket:
        store_type = 'Гипермаркет'
    pattern = CATEGORY_PATTERNS[category]
    if re.search(pattern, rubric_text):
        category_score, category_match = 30, 'rubric'
        category_reason = '30 — выбранная категория упоминается в рубриках 2ГИС; наличие товаров не проверено'
    elif re.search(pattern, name.casefold()):
        category_score, category_match = 15, 'name'
        category_reason = '15 — выбранная категория упоминается в названии; наличие товаров не проверено'
    else:
        category_score, category_match = 0, 'unconfirmed'
        category_reason = 'Ассортимент выбранной категории не подтверждён карточкой — уточните в магазине'
    phone, website = None, None
    for group in item.contact_groups:
        for contact in group.contacts:
            if contact.type == 'phone' and phone is None:
                value = (contact.value or contact.text or '').strip()
                if 5 <= len(re.sub(r'\D', '', value)) and len(value) <= 200 and not any(ord(c) < 32 for c in value):
                    phone = value
            elif contact.type == 'website' and website is None:
                website = clean_website(contact.url or contact.value or contact.text)
    address = (item.full_address_name or item.address_name or '').strip() or None
    reasons = [reason, category_reason, f'Поиск 2ГИС в Москве: «{query}»']
    contacts_score = 0
    for value, label in ((phone, 'телефон'), (website, 'сайт'), (address, 'адрес')):
        if value:
            contacts_score += 5
            reasons.append(f'5 — API предоставил {label}')
    return SupplierOut(source_id=item.id, name=name, category=category, phone=phone, website=website,
                       address=address, source_url=f'https://2gis.ru/moscow/firm/{quote(item.id, safe="")}',
                       relevance_score=business_score + category_score + contacts_score,
                       relevance_reasons=reasons, category_match=category_match,
                       source_categories=rubrics, store_type=store_type)


class SupplierService:
    def __init__(self, adapter: TwoGISAdapter, limit: int = 20, min_interval: float = 2):
        self.adapter, self.limit, self.min_interval = adapter, limit, min_interval
        self._lock = asyncio.Lock()
        self._next_search_at = 0.0

    async def search(self, category: Category) -> SupplierSearchResponse:
        if self._lock.locked():
            raise TwoGISError('two_gis_busy', 'Поиск уже выполняется. Дождитесь результата.', 503, 2)
        if monotonic() < self._next_search_at:
            raise TwoGISError('search_rate_limited', 'Слишком частый поиск. Повторите через 2 с.', 429, 2)
        async with self._lock:
            self._next_search_at = monotonic() + self.min_interval
            try:
                async with asyncio.timeout(26):
                    return await self._search(category)
            except TimeoutError:
                raise TwoGISError('two_gis_timeout', 'Превышено общее время поиска 2ГИС. Попробуйте позже.', 504) from None

    async def _search(self, category: Category) -> SupplierSearchResponse:
        term = CATEGORY_TERMS[category]
        queries = [f'продукты оптом {term}', f'оптовый продуктовый магазин {term}', 'продуктовая база']
        selected: dict[str, SupplierOut] = {}
        warnings = ['Рубрики и тип магазина — данные 2ГИС. Наличие товаров, цены и условия закупки уточняйте в магазине.']
        index, requests, truncated = 0, 0, False
        while index < len(queries) and requests < MAX_REQUESTS and len(selected) < self.limit:
            query = queries[index]
            requests += 1
            try:
                page = await self.adapter.search(query)
            except TwoGISError as error:
                if error.allow_contact_fallback and self.adapter.include_contacts and requests < MAX_REQUESTS:
                    self.adapter.include_contacts = False
                    warnings.append('Запрос с контактами отклонён. Поиск выполнен без закрытых полей контактов.')
                    continue  # Permission fallback consumes the same fixed request budget.
                if selected:
                    warnings.append('Показана частичная выдача: дополнительный запрос к 2ГИС не выполнен. ' + error.message)
                    truncated = True
                    break
                raise
            index += 1
            truncated |= page.total > len(page.items)
            for item in page.items:
                supplier = to_supplier(item, category, query)
                if supplier and (item.id not in selected or selected[item.id].relevance_score < supplier.relevance_score):
                    selected[item.id] = supplier
        if requests == MAX_REQUESTS and index < len(queries):
            truncated = True
        suppliers = sorted(selected.values(), key=lambda s: (-s.relevance_score, s.name.casefold(), s.source_id))
        truncated |= len(suppliers) > self.limit
        suppliers = suppliers[:self.limit]
        if suppliers and not any(s.phone or s.website for s in suppliers):
            warnings.append('Контакты не предоставлены API. Их доступность зависит от карточек и разрешений ключа; откройте магазин в 2ГИС.')
        if truncated:
            warnings.append('Выдача ограничена первыми страницами поиска и лимитом результатов; это не полный каталог Москвы.')
        return SupplierSearchResponse(suppliers=suppliers, total=len(suppliers), truncated=truncated, warnings=warnings)
