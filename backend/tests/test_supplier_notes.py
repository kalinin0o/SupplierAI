import os
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import Settings
from app.db.session import get_session
from app.main import create_app
from app.models.supplier_note import SupplierNote
from app.schemas.supplier_notes import SupplierNotesInput

FIELDS = ('minimum_order', 'approximate_price', 'certificates', 'delivery_terms', 'service_region', 'comment')


@pytest_asyncio.fixture
async def notes_api():
    url = os.getenv('TEST_DATABASE_URL')
    if not url:
        pytest.skip('Set TEST_DATABASE_URL to a dedicated migrated PostgreSQL database')
    engine = create_async_engine(url)
    app = create_app(Settings(_env_file=None, database_url=url))
    async with engine.connect() as connection:
        transaction = await connection.begin()

        async def override_session():
            async with AsyncSession(bind=connection, expire_on_commit=False, join_transaction_mode='create_savepoint') as session:
                yield session

        app.app.dependency_overrides[get_session] = override_session
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            yield client, connection
        await transaction.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_empty_get_does_not_create_row(notes_api):
    client, connection = notes_api
    supplier_id = 'notes-empty-' + uuid4().hex
    for _ in range(2):
        response = await client.get(f'/api/v1/suppliers/{supplier_id}/notes')
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        data = response.json()
        assert data['supplier_id'] == supplier_id
        assert all(data[field] is None for field in (*FIELDS, 'id', 'created_at', 'updated_at'))
    count = await connection.scalar(select(func.count()).select_from(SupplierNote).where(SupplierNote.supplier_id == supplier_id))
    assert count == 0


@pytest.mark.asyncio
async def test_create_get_update_and_clear(notes_api):
    client, connection = notes_api
    supplier_id = 'notes-crud-' + uuid4().hex
    path = f'/api/v1/suppliers/{supplier_id}/notes'
    values = {field: f'User fixture: {field}' for field in FIELDS}
    response = await client.put(path, json=values)
    assert response.status_code == 200, response.text
    created = response.json()
    assert created['id'] and created['created_at'] and created['updated_at']
    assert all(created[field] == values[field] for field in FIELDS)
    assert (await client.get(path)).json() == created
    changed = (await client.put(path, json={'comment': '  changed\nsecond line  ', 'minimum_order': ''})).json()
    assert changed['id'] == created['id']
    assert changed['created_at'] == created['created_at']
    assert changed['updated_at'] >= created['updated_at']
    assert changed['comment'] == 'changed\nsecond line'
    assert all(changed[field] is None for field in FIELDS if field != 'comment')
    cleared = (await client.put(path, json={})).json()
    assert all(cleared[field] is None for field in FIELDS)
    assert cleared['id'] == created['id']
    assert await connection.scalar(select(func.count()).select_from(SupplierNote).where(SupplierNote.supplier_id == supplier_id)) == 1


@pytest.mark.asyncio
async def test_different_branch_ids_have_independent_notes(notes_api):
    client, _ = notes_api
    a, b = 'branch-a-' + uuid4().hex, 'branch-b-' + uuid4().hex
    for supplier_id, text in ((a, 'First branch'), (b, 'Other branch')):
        response = await client.put(f'/api/v1/suppliers/{supplier_id}/notes', json={'comment': text})
        assert response.status_code == 200
    assert (await client.get(f'/api/v1/suppliers/{a}/notes')).json()['comment'] == 'First branch'
    assert (await client.get(f'/api/v1/suppliers/{b}/notes')).json()['comment'] == 'Other branch'


@pytest.mark.parametrize('field,limit', [('minimum_order', 500), ('approximate_price', 500), ('certificates', 2000), ('delivery_terms', 2000), ('service_region', 500), ('comment', 5000)])
def test_text_limits(field, limit):
    assert getattr(SupplierNotesInput(**{field: 'x' * limit}), field) == 'x' * limit
    with pytest.raises(ValidationError):
        SupplierNotesInput(**{field: 'x' * (limit + 1)})


@pytest.mark.parametrize('payload', [{'comment': 42}, {'comment': ['text']}, {'comment': 'bad\x00text'}, {'supplier_name': 'Do not store catalogue'}, {'supplier_id': 'other'}, {'id': str(uuid4())}])
def test_input_rejects_non_text_and_catalogue_fields(payload):
    with pytest.raises(ValidationError):
        SupplierNotesInput(**payload)


def test_api_validation_and_cors(client):
    assert client.put('/api/v1/suppliers/100/notes', json={'comment': 'x' * 5001}).status_code == 422
    assert client.put('/api/v1/suppliers/100/notes', json={'name': 'Not stored'}).status_code == 422
    assert client.get('/api/v1/suppliers/invalid.id/notes').status_code == 422
    assert client.get('/api/v1/suppliers/' + 'a' * 129 + '/notes').status_code == 422
    response = client.options('/api/v1/suppliers/100/notes', headers={
        'Origin': 'http://localhost:5173', 'Access-Control-Request-Method': 'PUT',
        'Access-Control-Request-Headers': 'content-type',
    })
    assert response.status_code == 200
    assert 'PUT' in response.headers['access-control-allow-methods']


@pytest.mark.parametrize('method,function', [('get', 'get_note'), ('put', 'put_note')])
def test_database_errors_are_sanitized(client, monkeypatch, method, function):
    error = OperationalError('private SQL statement', {'comment': 'private note'}, Exception('private database details'))
    monkeypatch.setattr(f'app.api.supplier_notes.{function}', AsyncMock(side_effect=error))
    response = getattr(client, method)('/api/v1/suppliers/100/notes', **({'json': {}} if method == 'put' else {}))
    assert response.status_code == 503
    assert response.json()['error']['code'] == 'database_unavailable'
    assert 'private' not in response.text


@pytest.mark.asyncio
async def test_committed_note_survives_new_application_and_connection_pool():
    url = os.getenv('TEST_DATABASE_URL')
    if not url:
        pytest.skip('Set TEST_DATABASE_URL to a dedicated migrated PostgreSQL database')
    supplier_id = 'restart-test-' + uuid4().hex
    path = f'/api/v1/suppliers/{supplier_id}/notes'
    engine = create_async_engine(url)
    try:
        first_app = create_app(Settings(_env_file=None, database_url=url))
        async with first_app.app.router.lifespan_context(first_app.app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=first_app), base_url='http://test') as client:
                response = await client.put(path, json={'comment': 'Persistence fixture, not supplier facts'})
                assert response.status_code == 200, response.text
                note_id = response.json()['id']
        # A fresh app and a fresh engine must read a committed record, not an in-memory cache.
        second_app = create_app(Settings(_env_file=None, database_url=url))
        async with second_app.app.router.lifespan_context(second_app.app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=second_app), base_url='http://test') as client:
                response = await client.get(path)
                assert response.status_code == 200
                assert response.json()['id'] == note_id
                assert response.json()['comment'] == 'Persistence fixture, not supplier facts'
    finally:
        async with engine.begin() as connection:
            await connection.execute(delete(SupplierNote).where(SupplierNote.supplier_id == supplier_id))
        await engine.dispose()
