import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

const supplierId = 'fixture-branch-1';
const supplier = {
  source_id: supplierId, name: 'Тестовая организация — fixture', category: 'grocery', city: 'Москва',
  source_categories: ['Продукты питания оптом'], store_type: 'Оптовая торговля продуктами',
  phone: null, website: null, address: 'Тестовый адрес', source_url: 'https://2gis.ru/moscow/firm/123',
  relevance_score: 60, relevance_reasons: ['Только fixture для теста'], category_match: 'unconfirmed',
  price: null, min_order_quantity: null, certificates: null, delivery: null,
};
const empty = {
  id: null, supplier_id: supplierId, minimum_order: null, approximate_price: null, certificates: null,
  delivery_terms: null, service_region: null, comment: null, created_at: null, updated_at: null,
};

async function findCard(page: Page) {
  await page.goto('/');
  await page.getByRole('button', { name: 'Найти', exact: true }).click();
  await expect(page.getByRole('article')).toHaveCount(1);
}

async function expand(page: Page) {
  await page.getByRole('article').locator('summary').filter({ hasText: /^Условия сотрудничества$/ }).click();
}

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/health', route => route.fulfill({ json: { status: 'ok', service: 'supplierai' } }));
  await page.route('**/api/v1/suppliers/search?**', route => route.fulfill({ json: { suppliers: [supplier], total: 1, truncated: false, warnings: [] } }));
});

test('notes load only on expansion, show loading and honest empty labels', async ({ page }) => {
  let requests = 0;
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/suppliers/*/notes', async route => {
    requests++;
    expect(route.request().method()).toBe('GET');
    await gate;
    await route.fulfill({ json: empty });
  });
  await findCard(page);
  expect(requests).toBe(0);
  await expand(page);
  await expect(page.getByText('Загружаем условия…')).toBeVisible();
  release();
  await expect(page.getByRole('button', { name: 'Редактировать', exact: true })).toBeVisible();
  for (const text of ['Не указан', 'Не указана', 'Не проверены', 'Не уточнены', 'Не уточнён', 'Заметок пока нет']) {
    await expect(page.getByText(text, { exact: true })).toBeVisible();
  }
  await expect(page.getByText('Условия сотрудничества и заметки внесены пользователем. Данные не предоставлены и не проверены 2ГИС.')).toBeVisible();
  await expand(page); await expand(page);
  expect(requests).toBe(1);
});

test('edit all fields, save, update card immediately and reload saved values', async ({ page }) => {
  let stored: Record<string, unknown> = { ...empty };
  let puts = 0;
  await page.route('**/suppliers/*/notes', async route => {
    if (route.request().method() === 'PUT') {
      puts++;
      stored = { ...stored, ...route.request().postDataJSON(), id: '00000000-0000-0000-0000-000000000001', created_at: '2026-12-02T10:00:00Z', updated_at: '2026-12-02T10:00:00Z' };
    }
    await route.fulfill({ json: stored });
  });
  await findCard(page); await expand(page);
  await page.getByRole('button', { name: 'Редактировать', exact: true }).click();
  const values = [
    ['Минимальный объём заказа', 'Тестовое условие MOQ'], ['Примерная цена', 'Тестовая пользовательская цена'],
    ['Сертификаты / документы', 'Нужна проверка документов'], ['Условия доставки', 'Обсудить с магазином'],
    ['Регион работы', 'Уточнить регион'], ['Моя заметка', 'Личная тестовая заметка\nВторая строка'],
  ];
  for (const [label, value] of values) await page.getByRole('textbox', { name: label, exact: true }).fill(value);
  await page.getByRole('button', { name: 'Сохранить', exact: true }).click();
  await expect(page.getByText('Условия сотрудничества и заметка сохранены.', { exact: true })).toBeVisible();
  expect(puts).toBe(1);
  await expect(page.getByText('Тестовое условие MOQ', { exact: true })).toBeVisible();
  await page.reload();
  await page.getByRole('button', { name: 'Найти', exact: true }).click();
  await expand(page);
  await expect(page.getByText('Тестовое условие MOQ', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Редактировать', exact: true }).click();
  for (const [label, value] of values) await expect(page.getByRole('textbox', { name: label, exact: true })).toHaveValue(value);
  await page.getByRole('button', { name: 'Отмена', exact: true }).click();
});

test('save error keeps draft, permits retry and fits mobile viewport', async ({ page }) => {
  let puts = 0;
  await page.route('**/suppliers/*/notes', async route => {
    if (route.request().method() === 'PUT') {
      puts++;
      if (puts === 1) return route.fulfill({ status: 503, json: { error: { code: 'database_unavailable', message: 'База временно недоступна' } } });
      return route.fulfill({ json: { ...empty, ...route.request().postDataJSON(), id: '00000000-0000-0000-0000-000000000001' } });
    }
    return route.fulfill({ json: empty });
  });
  await findCard(page); await expand(page);
  await page.getByRole('button', { name: 'Редактировать', exact: true }).click();
  const field = page.getByRole('textbox', { name: 'Моя заметка', exact: true });
  await field.fill('Не потерять введённый текст');
  await page.getByRole('button', { name: 'Сохранить', exact: true }).click();
  await expect(page.getByRole('alert', { name: 'Не удалось сохранить' })).toContainText('База временно недоступна');
  await expect(field).toHaveValue('Не потерять введённый текст');
  await page.setViewportSize({ width: 390, height: 900 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.getByRole('button', { name: 'Сохранить', exact: true }).click();
  await expect(page.getByText('Условия сотрудничества и заметка сохранены.', { exact: true })).toBeVisible();
});

test('load errors can be retried and cancel does not save draft', async ({ page }) => {
  let gets = 0; let puts = 0;
  await page.route('**/suppliers/*/notes', route => {
    if (route.request().method() === 'PUT') puts++;
    else gets++;
    if (gets === 1) return route.fulfill({ status: 503, json: { error: { message: 'Попробуйте позже' } } });
    return route.fulfill({ json: empty });
  });
  await findCard(page); await expand(page);
  await expect(page.getByRole('alert', { name: 'Не удалось загрузить условия' })).toBeVisible();
  await page.getByRole('button', { name: 'Повторить загрузку', exact: true }).click();
  await page.getByRole('button', { name: 'Редактировать', exact: true }).click();
  await page.getByRole('textbox', { name: 'Моя заметка', exact: true }).fill('Несохранённый текст');
  await page.getByRole('button', { name: 'Отмена', exact: true }).click();
  await expect(page.getByText('Заметок пока нет', { exact: true })).toBeVisible();
  expect(puts).toBe(0);
});
