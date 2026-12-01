import { useEffect, useRef, useState } from 'react';
import { Alert, Button, Group, Loader, SimpleGrid, Stack, Text, Textarea } from '@mantine/core';
import { getSupplierNotes, NOTE_KEYS, putSupplierNotes } from './api';
import type { NoteKey, SupplierNotes as NotesData } from './api';

const fields: { key: NoteKey; label: string; empty: string; limit: number }[] = [
  { key: 'minimum_order', label: 'Минимальный объём заказа', empty: 'Не указан', limit: 500 },
  { key: 'approximate_price', label: 'Примерная цена', empty: 'Не указана', limit: 500 },
  { key: 'certificates', label: 'Сертификаты / документы', empty: 'Не проверены', limit: 2000 },
  { key: 'delivery_terms', label: 'Условия доставки', empty: 'Не уточнены', limit: 2000 },
  { key: 'service_region', label: 'Регион работы', empty: 'Не уточнён', limit: 500 },
  { key: 'comment', label: 'Моя заметка', empty: 'Заметок пока нет', limit: 5000 },
];

function draftFrom(notes: NotesData): Record<NoteKey, string> {
  return Object.fromEntries(NOTE_KEYS.map(key => [key, notes[key] ?? ''])) as Record<NoteKey, string>;
}

export default function SupplierNotes({ supplierId }: { supplierId: string }) {
  const [opened, setOpened] = useState(false);
  const [notes, setNotes] = useState<NotesData | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Record<NoteKey, string> | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const loaded = useRef(false);
  const saveController = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!opened || loaded.current) return;
    const controller = new AbortController();
    let active = true;
    setLoading(true); setLoadError(null);
    getSupplierNotes(supplierId, controller.signal).then(result => {
      if (active) { loaded.current = true; setNotes(result); }
    }).catch(reason => {
      if (active && !controller.signal.aborted) setLoadError(reason instanceof Error ? reason.message : 'Не удалось загрузить условия.');
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; controller.abort(); };
  }, [opened, supplierId, retry]);

  useEffect(() => () => { saveController.current?.abort(); saveController.current = null; }, []);

  async function save() {
    if (!draft || saving) return;
    const controller = new AbortController();
    saveController.current = controller;
    setSaving(true); setSaveError(null); setSaved(false);
    try {
      const result = await putSupplierNotes(supplierId, draft, controller.signal);
      if (saveController.current === controller) {
        setNotes(result); setDraft(draftFrom(result)); setEditing(false); setSaved(true);
      }
    } catch (reason) {
      if (saveController.current === controller && !controller.signal.aborted) {
        setSaveError(reason instanceof Error ? reason.message : 'Не удалось сохранить заметку.');
      }
    } finally { if (saveController.current === controller) setSaving(false); }
  }

  return <details className="supplier-notes" onToggle={event => setOpened(event.currentTarget.open)}>
    <summary>Условия сотрудничества</summary>
    <Stack gap="sm" mt="sm">
      <Text size="xs" c="dimmed">Условия сотрудничества и заметки внесены пользователем. Данные не предоставлены и не проверены 2ГИС.</Text>
      <Text size="xs" c="dimmed">Однопользовательский MVP: данные общие для всех, кто имеет доступ к приложению.</Text>
      {loading && <Group role="status" aria-live="polite" gap="xs"><Loader size="xs" /><Text size="sm">Загружаем условия…</Text></Group>}
      {loadError && <Alert color="red" title="Не удалось загрузить условия"><Text size="sm">{loadError}</Text><Button variant="subtle" size="xs" mt="xs" onClick={() => setRetry(value => value + 1)}>Повторить загрузку</Button></Alert>}
      {saved && <Alert color="teal" title="Сохранено" role="status">Условия сотрудничества и заметка сохранены.</Alert>}
      {notes && !editing && <>
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="sm">
          {fields.map(field => <div key={field.key}><Text size="xs" c="dimmed">{field.label}</Text><Text size="sm" className="notes-value">{notes[field.key] ?? field.empty}</Text></div>)}
        </SimpleGrid>
        <Button variant="light" size="xs" style={{ alignSelf: 'flex-start' }} onClick={() => {
          setDraft(draftFrom(notes)); setEditing(true); setSaveError(null); setSaved(false);
        }}>Редактировать</Button>
      </>}
      {editing && draft && <form onSubmit={event => { event.preventDefault(); void save(); }}>
        <Stack gap="sm">
          {fields.map(field => <Textarea key={field.key} label={field.label} description={`До ${field.limit} символов`} maxLength={field.limit}
            autosize minRows={field.key === 'comment' ? 3 : 1} maxRows={6} value={draft[field.key]} disabled={saving}
            onChange={event => { const value = event.currentTarget.value; setDraft(previous => previous ? { ...previous, [field.key]: value } : previous); }} />)}
          {saveError && <Alert color="red" title="Не удалось сохранить">{saveError}</Alert>}
          <Group gap="sm"><Button type="submit" size="xs" loading={saving}>Сохранить</Button><Button type="button" variant="subtle" size="xs" disabled={saving} onClick={() => { setEditing(false); setSaveError(null); }}>Отмена</Button></Group>
        </Stack>
      </form>}
    </Stack>
  </details>;
}
