import { expect, test } from '@playwright/test';

const supplier = {
  source_id: '123', source_categories: ['Продукты питания оптом', 'Мясо / Полуфабрикаты'], store_type: 'Оптовая торговля продуктами',
  name: 'Тестовый поставщик — только fixture', category: 'meat', city: 'Москва',
  phone: '+74951234567', website: 'https://supplier.example/', address: 'Тестовая улица, 1',
  source_url: 'https://2gis.ru/moscow/firm/123', relevance_score: 100,
  relevance_reasons: ['55 — оптовая торговля подтверждена рубриками 2ГИС', '30 — категория упоминается в рубриках', '5 — API предоставил телефон', '5 — API предоставил сайт', '5 — API предоставил адрес'],
  category_match: 'rubric', price: null, min_order_quantity: null, certificates: null, delivery: null,
};

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', route => route.fulfill({ json: { status: 'ok', service: 'supplierai' } }));
});

test('search button sends category and Moscow, renders sorted cards and source links', async ({ page }) => {
  await page.route('**/api/v1/suppliers/search?**', async route => {
    const url = new URL(route.request().url());
    expect(url.searchParams.get('category')).toBe('meat');
    expect(url.searchParams.get('city')).toBe('Москва');
    expect(url.searchParams.has('key')).toBeFalsy();
    await route.fulfill({ json: { suppliers: [{ ...supplier, source_id: '124', name: 'Без контактов', phone: null, website: null, address: null, source_url: 'https://2gis.ru/moscow/firm/124', relevance_score: 80 }, supplier], total: 2, warnings: [], truncated: false } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Найти', exact: true }).click();
  await expect(page.getByRole('article')).toHaveCount(2);
  const first = page.getByRole('article').first();
  await expect(first.getByRole('heading')).toHaveText(supplier.name);
  await expect(first.getByRole('link', { name: supplier.phone })).toHaveAttribute('href', 'tel:+74951234567');
  await expect(first.getByRole('link', { name: /Открыть в 2ГИС/ })).toHaveAttribute('href', supplier.source_url);
  await expect(first).toContainText('Рубрики 2ГИС');
  await expect(first).not.toContainText('Минимальный заказ');
  await expect(page.getByRole('article').last().getByText('Не предоставлен API 2ГИС')).toHaveCount(3);
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  }
});

test('selecting dairy changes request category and loading prevents duplicate clicks', async ({ page }) => {
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/v1/suppliers/search?**', async route => {
    expect(new URL(route.request().url()).searchParams.get('category')).toBe('dairy');
    await gate;
    await route.fulfill({ json: { suppliers: [], total: 0, warnings: [], truncated: false } });
  });
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Категория товара', exact: true }).click();
  await page.getByRole('option', { name: 'Молочная продукция', exact: true }).click();
  await page.getByRole('button', { name: 'Найти', exact: true }).click();
  await expect(page.getByText('Ищем магазины в 2ГИС…')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Ищем…' })).toBeDisabled();
  release();
  await expect(page.getByText('Организации не найдены', { exact: true })).toBeVisible();
});

test('source error displays error instead of empty results or fabricated cards', async ({ page }) => {
  await page.route('**/api/v1/suppliers/search?**', route => route.fulfill({ status: 429, json: { error: { code: 'two_gis_rate_limited', message: 'Повторите через 30 с.' } } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Найти', exact: true }).click();
  await expect(page.getByRole('alert', { name: 'Поиск не выполнен' })).toContainText('Повторите через 30 с.');
  await expect(page.getByRole('article')).toHaveCount(0);
  await expect(page.getByText('Организации не найдены', { exact: true })).toHaveCount(0);
});
