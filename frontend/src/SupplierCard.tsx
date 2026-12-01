import { Anchor, Badge, Group, Paper, Stack, Text, Title } from '@mantine/core';
import type { Supplier } from './api';
import SupplierNotes from './SupplierNotes';

function safeWebLink(value: string | null): string | undefined {
  if (!value) return undefined;
  try { const url = new URL(value); return ['https:', 'http:'].includes(url.protocol) && !url.username && !url.password ? url.href : undefined; }
  catch { return undefined; }
}

export default function SupplierCard({ supplier }: { supplier: Supplier }) {
  const website = safeWebLink(supplier.website);
  const source = safeWebLink(supplier.source_url);
  const firstPhone = supplier.phone?.split(';')[0].replace(/[^+\d]/g, '');
  return <Paper component="article" withBorder p="lg" radius="md" className="supplier-card">
    <Stack gap="sm">
      <Group justify="space-between" align="start" wrap="wrap">
        <div><Title order={3} size="h4">{supplier.name}</Title><Text size="xs" c="dimmed">{supplier.city}</Text></div>
        <Badge color="teal" variant="light">Соответствие: {supplier.relevance_score}/100</Badge>
      </Group>
      {supplier.store_type && <Text size="sm" fw={600}>{supplier.store_type}</Text>}
      {supplier.source_categories.length > 0 && <Text size="xs" c="dimmed">Рубрики 2ГИС: {supplier.source_categories.join(', ')}</Text>}
      {supplier.category_match === 'unconfirmed' && <Text size="sm" c="orange.8">Выбранный ассортимент не подтверждён карточкой — уточните в магазине.</Text>}
      <Text size="sm"><b>Телефон:</b> {supplier.phone ? <Anchor size="sm" href={firstPhone && /^\+?\d{5,}$/.test(firstPhone) ? `tel:${firstPhone}` : undefined}>{supplier.phone}</Anchor> : 'Не предоставлен API 2ГИС'}</Text>
      <Text size="sm"><b>Сайт:</b> {website ? <Anchor size="sm" href={website} target="_blank" rel="noopener noreferrer">{supplier.website}</Anchor> : 'Не предоставлен API 2ГИС'}</Text>
      <Text size="sm"><b>Адрес:</b> {supplier.address ?? 'Не предоставлен API 2ГИС'}</Text>
      <details className="relevance-details" open>
        <summary>Почему организация показана</summary>
        <ul>{supplier.relevance_reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>
      </details>
      <Text size="xs" c="dimmed">Оценка отражает соответствие запросу и полноту карточки, а не надёжность компании. Наличие товаров и условия закупки уточняйте напрямую.</Text>
      {source && <Anchor href={source} target="_blank" rel="noopener noreferrer" size="sm">Открыть в 2ГИС ↗</Anchor>}
      <SupplierNotes key={supplier.source_id} supplierId={supplier.source_id} />
    </Stack>
  </Paper>;
}
