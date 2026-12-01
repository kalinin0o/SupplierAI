import io
import logging

import httpx
import pytest
from pydantic import SecretStr

from app.api.router import get_supplier_service
from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.integrations.two_gis import API_URL, MOSCOW_CITY_ID, PAGE_SIZE, MAX_RESPONSE_BYTES, TwoGISAdapter
from app.services.supplier import SupplierService

TEST_KEY = 'test-secret-only-not-a-real-key'


def branch(source_id='100', name='Тестовый оптовый продуктовый магазин', rubrics=None, **extra):
    return {'id': source_id, 'type': 'branch', 'name': name, 'address_name': 'Тестовая улица, 1',
            'rubrics': [{'name': r} for r in (rubrics if rubrics is not None else ['Продукты питания оптом'])], **extra}


def success(items, total=None):
    return {'meta': {'code': 200}, 'result': {'items': items, 'total': len(items) if total is None else total}}


@pytest.fixture
def mock_search(client):
    clients = []

    def install(payload=None, status=200, headers=None, exception=None, limit=20, key=TEST_KEY):
        calls = []

        def handler(request):
            calls.append(request)
            if exception:
                raise exception
            body = payload(request, len(calls)) if callable(payload) else payload
            if isinstance(body, bytes):
                return httpx.Response(status, content=body, headers=headers)
            return httpx.Response(status, json=body if body is not None else success([]), headers=headers)

        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        clients.append(http_client)
        adapter = TwoGISAdapter(http_client, SecretStr(key))
        service = SupplierService(adapter, limit, min_interval=0)
        client.app.app.dependency_overrides[get_supplier_service] = lambda: service
        return calls

    yield install
    for http_client in clients:
        client.portal.call(http_client.aclose)


@pytest.mark.parametrize('category,term', [('meat', 'мясо'), ('dairy', 'молочная продукция'), ('produce', 'овощи и фрукты'), ('grocery', 'бакалея')])
def test_category_city_and_bounded_requests(client, mock_search, category, term):
    calls = mock_search(success([branch()]))
    response = client.get('/api/v1/suppliers/search', params={'category': category, 'city': 'Москва'})
    assert response.status_code == 200
    assert response.json()['total'] == 1
    assert response.json()['suppliers'][0]['category'] == category
    assert 1 <= len(calls) <= 3
    assert [r.url.params['q'] for r in calls] == [f'продукты оптом {term}', f'оптовый продуктовый магазин {term}', 'продуктовая база']
    for request in calls:
        assert str(request.url).split('?')[0] == API_URL
        assert request.url.params['city_id'] == MOSCOW_CITY_ID
        assert request.url.params['type'] == 'branch'
        assert request.url.params['page'] == '1'
        assert request.url.params['page_size'] == str(PAGE_SIZE) == '10'
        assert request.url.params['key'] == TEST_KEY


def test_early_stop_saves_quota(client, mock_search):
    calls = mock_search(success([branch()]), limit=1)
    assert client.get('/api/v1/suppliers/search?category=meat').json()['total'] == 1
    assert len(calls) == 1


def test_deduplicate_by_branch_id_only_and_keep_network_branches(client, mock_search):
    a = branch('100', name='METRO, гипермаркет', rubrics=['Гипермаркеты'])
    b = branch('101', name='METRO, гипермаркет', rubrics=['Гипермаркеты'])
    mock_search(success([a, a, b]))
    suppliers = client.get('/api/v1/suppliers/search?category=meat').json()['suppliers']
    assert {s['source_id'] for s in suppliers} == {'100', '101'}
    assert len(suppliers) == 2  # Same name, same address and same network are not merged.
    assert suppliers[0]['source_url'].startswith('https://2gis.ru/moscow/firm/')


@pytest.mark.parametrize('name,rubrics', [
    ('Магазин продуктов', ['Продуктовые магазины']), ('Строительный гипермаркет', ['Строительные гипермаркеты']),
    ('Оптовая база автозапчастей', ['Автозапчасти']), ('Молочная кухня', ['Молочные кухни']),
    ('Оптовая база химического сырья', ['Химическое сырьё']),
])
def test_non_target_stores_are_excluded(client, mock_search, name, rubrics):
    mock_search(success([branch(name=name, rubrics=rubrics)]))
    assert client.get('/api/v1/suppliers/search?category=meat').json()['suppliers'] == []


def test_hypermarket_is_candidate_without_claiming_wholesale_or_stock(client, mock_search):
    mock_search(success([branch(name='METRO, гипермаркет', rubrics=['Гипермаркеты'])]))
    supplier = client.get('/api/v1/suppliers/search?category=dairy').json()['suppliers'][0]
    assert supplier['store_type'] == 'Гипермаркет'
    assert supplier['source_categories'] == ['Гипермаркеты']
    assert supplier['category_match'] == 'unconfirmed'
    assert any('оптовые условия нужно уточнить' in s for s in supplier['relevance_reasons'])
    assert any('не подтверждён' in s for s in supplier['relevance_reasons'])


@pytest.mark.parametrize('name,store_type', [('Мелкооптовая продуктовая база', 'Мелкооптовая торговля продуктами'), ('Оптово-розничный продуктовый магазин', 'Оптово-розничная торговля продуктами')])
def test_store_type_is_based_on_source(client, mock_search, name, store_type):
    mock_search(success([branch(name=name)]))
    assert client.get('/api/v1/suppliers/search?category=meat').json()['suppliers'][0]['store_type'] == store_type


def test_contacts_are_optional_and_commercial_terms_never_invented(client, mock_search):
    mock_search(success([branch()]))
    supplier = client.get('/api/v1/suppliers/search?category=meat').json()['suppliers'][0]
    for field in ('phone', 'website', 'price', 'min_order_quantity', 'certificates', 'delivery'):
        assert supplier[field] is None
    assert supplier['category_match'] == 'unconfirmed'


def test_contacts_full_address_and_rubric_category_sorting(client, mock_search):
    contacts = [{'contacts': [{'type': 'phone', 'value': '+74951234567'}, {'type': 'website', 'url': 'https://supplier.example'}]}]
    best = branch('101', rubrics=['Продукты питания оптом', 'Мясо / Полуфабрикаты'], contact_groups=contacts,
                  full_address_name='Москва, Тестовая улица, 1')
    mock_search(success([branch('100'), best]))
    result = client.get('/api/v1/suppliers/search?category=meat').json()['suppliers']
    assert result[0]['source_id'] == '101'
    assert result[0]['phone'] == '+74951234567'
    assert result[0]['website'] == 'https://supplier.example'
    assert result[0]['address'] == 'Москва, Тестовая улица, 1'
    assert result[0]['category_match'] == 'rubric'
    assert result[0]['relevance_score'] == 100


def test_unsafe_website_and_missing_address(client, mock_search):
    mock_search(success([branch(address_name=None, contact_groups=[{'contacts': [{'type': 'website', 'url': 'javascript:alert(1)'}]}])]))
    supplier = client.get('/api/v1/suppliers/search?category=meat').json()['suppliers'][0]
    assert supplier['website'] is None
    assert supplier['address'] is None


def test_nullable_contact_groups_and_category_not_inferred_from_vegetable_oil(client, mock_search):
    mock_search(success([branch(name='Оптовый продуктовый магазин растительного масла', contact_groups=[{'contacts': None}])]))
    supplier = client.get('/api/v1/suppliers/search?category=dairy').json()['suppliers'][0]
    assert supplier['phone'] is None
    assert supplier['category_match'] == 'unconfirmed'


@pytest.mark.parametrize('code,expected,error_code', [(401, 503, 'two_gis_access_denied'), (403, 503, 'two_gis_access_denied'), (429, 429, 'two_gis_rate_limited'), (500, 503, 'two_gis_unavailable'), (503, 503, 'two_gis_unavailable'), (504, 504, 'two_gis_timeout'), (408, 504, 'two_gis_timeout'), (400, 502, 'two_gis_bad_response')])
@pytest.mark.parametrize('in_meta', [True, False])
def test_errors_in_http_or_meta_are_handled_without_leaking_key(client, mock_search, code, expected, error_code, in_meta):
    body = {'meta': {'code': code, 'error': {'type': 'AccessDenied', 'message': f'secret: {TEST_KEY}'}}}
    calls = mock_search(body, status=200 if in_meta else code, headers={'Retry-After': '12'})
    response = client.get('/api/v1/suppliers/search?category=meat')
    assert response.status_code == expected
    assert response.json()['error']['code'] == error_code
    assert TEST_KEY not in response.text
    assert len(calls) == (2 if code == 403 else 1)  # Only one permission fallback; no 401/429/5xx retries.
    if code == 429:
        assert response.headers['retry-after'] == '12'
        client.get('/api/v1/suppliers/search?category=meat')
        assert len(calls) == 1


def test_permission_fallback_counts_toward_budget_and_disables_contacts(client, mock_search):
    def payload(request, call):
        if 'items.contact_groups' in request.url.params['fields']:
            return {'meta': {'code': 403}}
        return success([branch()])
    calls = mock_search(payload, limit=1)
    result = client.get('/api/v1/suppliers/search?category=meat').json()
    assert result['total'] == 1
    assert len(calls) == 2
    assert 'items.contact_groups' not in calls[-1].url.params['fields']
    assert any('без закрытых полей' in warning for warning in result['warnings'])


def test_valid_empty_meta_404_is_not_a_source_error(client, mock_search):
    mock_search({'meta': {'code': 404, 'error': {'type': 'itemNotFound'}}})
    response = client.get('/api/v1/suppliers/search?category=meat')
    assert response.status_code == 200
    assert response.json()['suppliers'] == []


@pytest.mark.parametrize('payload', [b'<html>invalid</html>', {}, {'meta': {'code': 200}}, {'meta': {'code': 200}, 'result': {'total': 1}}, success([{'id': '100', 'type': 'stop', 'name': 'Stop'}]), b'x' * (MAX_RESPONSE_BYTES + 1)])
def test_invalid_response_is_not_empty_success(client, mock_search, payload):
    mock_search(payload)
    assert client.get('/api/v1/suppliers/search?category=meat').status_code == 502


@pytest.mark.parametrize('error', [httpx.ReadTimeout('timeout'), httpx.ConnectError('connection')])
def test_network_errors_do_not_expose_request_url(client, mock_search, error):
    mock_search(exception=error)
    assert client.get('/api/v1/suppliers/search?category=meat').status_code == (504 if isinstance(error, httpx.TimeoutException) else 503)


def test_missing_key_makes_no_http_requests(client, mock_search):
    calls = mock_search(key='')
    response = client.get('/api/v1/suppliers/search?category=meat')
    assert response.status_code == 503
    assert response.json()['error']['code'] == 'two_gis_not_configured'
    assert not calls


def test_key_is_secret_in_settings_and_http_logging_is_suppressed(client, mock_search):
    settings = Settings(_env_file=None, database_url='postgresql+asyncpg://test:test@localhost/test', **{'2GIS_API_KEY': TEST_KEY})
    assert TEST_KEY not in repr(settings)
    assert TEST_KEY not in settings.model_dump_json()
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    try:
        calls = mock_search(success([branch()]), limit=1)
        assert client.get('/api/v1/suppliers/search?category=meat').status_code == 200
        logging.getLogger('httpx').info('HTTP GET https://catalog.api.2gis.com/?key=%s', TEST_KEY)
        logging.getLogger('httpcore.http11').warning('request URL key=%s', TEST_KEY)
        assert calls
        assert TEST_KEY not in stream.getvalue()
    finally:
        root.removeHandler(handler)


def test_results_are_not_cached_or_saved(client, mock_search):
    calls = mock_search(success([branch()]), limit=1)
    client.get('/api/v1/suppliers/search?category=meat')
    client.get('/api/v1/suppliers/search?category=meat')
    assert len(calls) == 2


def test_partial_results_report_later_source_failure(client, mock_search):
    def payload(request, call):
        return success([branch()]) if call == 1 else {'meta': {'code': 503}}
    calls = mock_search(payload)
    result = client.get('/api/v1/suppliers/search?category=meat').json()
    assert result['total'] == 1
    assert result['truncated']
    assert len(calls) == 2
    assert any('частичная выдача' in warning for warning in result['warnings'])


def test_limit_and_no_pagination(client, mock_search):
    calls = mock_search(success([branch(str(i)) for i in range(10)], total=1000), limit=3)
    result = client.get('/api/v1/suppliers/search?category=meat').json()
    assert result['total'] == 3
    assert result['truncated']
    assert len(calls) == 1


@pytest.mark.parametrize('query', ['category=invalid', 'category=meat&city=London', 'category=meat&city=Санкт-Петербург', 'city=Москва'])
def test_invalid_search_never_uses_key_or_quota(client, mock_search, query):
    calls = mock_search()
    assert client.get('/api/v1/suppliers/search?' + query).status_code == 422
    assert not calls
