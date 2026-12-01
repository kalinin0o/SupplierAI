import { useEffect, useRef, useState } from 'react';
import { Alert, Anchor, Badge, Button, Container, Group, Loader, Paper, Select, Stack, Text, TextInput, Title } from '@mantine/core';
import { CATEGORIES, checkHealth, searchSuppliers } from './api';
import type { Category, SearchResult } from './api';
import SupplierCard from './SupplierCard';

type BackendStatus = 'checking' | 'online' | 'offline';

export default function App() {
  const [status, setStatus] = useState<BackendStatus>('checking');
  const [attempt, setAttempt] = useState(0);
  const [category, setCategory] = useState<Category>('meat');
  const [resultCategory, setResultCategory] = useState<Category | null>(null);
  const [result, setResult] = useState<SearchResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const searchController = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    let active = true;
    setStatus('checking');
    checkHealth(controller.signal).then(() => { if (active) setStatus('online'); })
      .catch(() => { if (active) setStatus('offline'); })
      .finally(() => window.clearTimeout(timer));
    return () => { active = false; controller.abort(); window.clearTimeout(timer); };
  }, [attempt]);
  useEffect(() => () => searchController.current?.abort(), []);

  async function search() {
    searchController.current?.abort();
    const controller = new AbortController();
    searchController.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 28000);
    setLoading(true); setError(null); setResult(null); setResultCategory(category);
    try { const next = await searchSuppliers(category, controller.signal); if (searchController.current === controller) setResult(next); }
    catch (reason) {
      if (searchController.current === controller) setError(controller.signal.aborted
        ? 'Поиск занял слишком много времени. Попробуйте позже.'
        : reason instanceof Error ? reason.message : 'Не удалось выполнить поиск.');
    } finally { window.clearTimeout(timer); if (searchController.current === controller) setLoading(false); }
  }

  const suppliers = result ? [...result.suppliers].sort((a, b) => b.relevance_score - a.relevance_score || a.name.localeCompare(b.name, 'ru')) : [];
  return <Container size="lg" py="xl">
    <header className="header">
      <a className="brand" href="#">Supplier<span>AI</span><span className="brand-dot">●</span></a>
      <Group gap="sm"><Text size="sm" c="dimmed">Оптовые магазины для HoReCa</Text><Badge color="gray" variant="light">MVP · Москва</Badge></Group>
    </header>
    <main>
      <section className="hero">
        <Text className="eyebrow">РЕАЛЬНЫЕ ОРГАНИЗАЦИИ · ОТКРЫТЫЕ ИСТОЧНИКИ</Text>
        <Title order={1}>Поиск оптовых продуктовых магазинов Москвы</Title>
        <Text className="hero-copy" c="dimmed">Оптовые магазины, мелкооптовые базы и гипермаркеты по данным 2ГИС. Показываем адреса, доступные контакты и основания попадания в выдачу.</Text>
      </section>
      <div className="search-workspace">
        <Paper withBorder p="xl" radius="lg" component="section" className="search-panel">
          <Stack gap="lg">
            <div><Text className="eyebrow">01 / ВАШ ЗАПРОС</Text><Title order={2} size="h3">Что нужно вашей кухне?</Title></div>
            <form onSubmit={event => { event.preventDefault(); if (!loading) void search(); }}>
              <Stack gap="md">
                <Select label="Категория товара" data={[...CATEGORIES]} value={category} allowDeselect={false}
                  onChange={value => { if (value) setCategory(value as Category); }} disabled={loading} />
                <TextInput label="Город" value="Москва" readOnly description="Поиск ограничен городом Москва в каталоге 2ГИС." />
                <Button type="submit" size="md" fullWidth loading={loading}>{loading ? 'Ищем…' : 'Найти'}</Button>
              </Stack>
            </form>
            <Alert color="teal" variant="light" title="Как читать выдачу">Результаты отсортированы по соответствию запросу и полноте карточки. Рубрики не подтверждают наличие конкретных товаров или оптовые условия гипермаркета.</Alert>
          </Stack>
        </Paper>
        <section className="search-results" aria-busy={loading} aria-label="Результаты поиска">
          <Group justify="space-between" mb="md"><Text className="eyebrow" mb={0}>02 / МАГАЗИНЫ</Text><Badge color="gray" variant="outline">{result ? `Найдено: ${result.total}` : '2ГИС'}</Badge></Group>
          {resultCategory && <Text size="sm" c="dimmed" mb="md">{CATEGORIES.find(c => c.value === resultCategory)?.label} · Москва</Text>}
          {loading && <Paper withBorder p="xl" radius="lg"><Group role="status" aria-live="polite"><Loader size="sm" /><Text>Ищем магазины в 2ГИС…</Text></Group></Paper>}
          {error && <Alert color="red" role="alert" title="Поиск не выполнен">{error}</Alert>}
          {!loading && !error && !result && <Paper withBorder p="xl" radius="lg"><div className="empty-state"><div className="empty-symbol" aria-hidden="true">⌕</div><Title order={2} size="h3">Выберите категорию и нажмите «Найти»</Title><Text c="dimmed" size="sm" mt="sm">Здесь появятся магазины Москвы с адресами и ссылками на карточки 2ГИС.</Text></div></Paper>}
          {result && <Stack gap="md">
            {result.total === 0 && <Alert color="gray" title="Организации не найдены">В ограниченной выдаче 2ГИС не найдено подходящих магазинов. Попробуйте другую категорию. Пустая выдача не означает отсутствие магазинов в Москве.</Alert>}
            {suppliers.map(supplier => <SupplierCard key={supplier.source_url} supplier={supplier} />)}
            {result.warnings.map((warning, index) => <Text key={index} size="xs" c="dimmed">{warning}</Text>)}
          </Stack>}
        </section>
      </div>
      <Text size="xs" c="dimmed" mt="xl">Телефон и сайт отображаются, только если предоставлены API и разрешениями ключа. Цены, наличие товаров, доставка и минимальная партия не предполагаются.</Text>
    </main>
    <footer className="footer">
      <Text size="xs" c="dimmed">Данные: <Anchor size="xs" href="https://2gis.ru/moscow" target="_blank" rel="noopener noreferrer">2ГИС</Anchor></Text>
      <Group gap="xs" role="status" aria-live="polite"><span className={`status-dot ${status}`} /><Text size="xs">{status === 'checking' ? 'Проверяем backend…' : status === 'online' ? 'Backend доступен' : 'Backend недоступен'}</Text><Button variant="subtle" size="compact-xs" onClick={() => setAttempt(value => value + 1)} disabled={status === 'checking'}>Проверить</Button></Group>
    </footer>
  </Container>;
}
