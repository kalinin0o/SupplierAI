import { useEffect, useState } from 'react';
import { Alert, Badge, Button, Container, Group, Paper, SimpleGrid, Stack, Text, Textarea, TextInput, Title } from '@mantine/core';
import { checkHealth } from './api';

type BackendStatus = 'checking' | 'online' | 'offline';

export default function App() {
  const [status, setStatus] = useState<BackendStatus>('checking');
  const [attempt, setAttempt] = useState(0);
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

  return (
    <Container size="lg" py="xl">
      <header className="header">
        <a className="brand" href="#">Supplier<span>AI</span><span className="brand-dot">●</span></a>
        <Group gap="sm"><Text size="sm" c="dimmed">Для профессионалов HoReCa</Text><Badge color="gray" variant="light">MVP · этап 1</Badge></Group>
      </header>
      <main>
        <section className="hero">
          <Text className="eyebrow">ЗАКУПКИ НАЧИНАЮТСЯ С ВЫБОРА</Text>
          <Title order={1}>Ваш следующий поставщик.<br /><span>Скоро — в одном поиске.</span></Title>
          <Text className="hero-copy" c="dimmed">Готовим сервис поиска и сравнения поставщиков продуктов для ресторанов, кафе и отелей. Реальные источники, понятные условия, обоснованный выбор.</Text>
        </section>
        <SimpleGrid cols={{ base: 1, md: 2 }} spacing="xl" className="workspace">
          <Paper withBorder p={{ base: 'lg', sm: 'xl' }} radius="lg" component="section">
            <Stack gap="lg">
              <div><Text className="eyebrow">01 / ВАШ ЗАПРОС</Text><Title order={2} size="h3">Что нужно вашей кухне?</Title></div>
              <form onSubmit={(event) => event.preventDefault()} aria-describedby="search-note">
                <Stack gap="md">
                  <TextInput label="Товар" placeholder="Например, сыр моцарелла" maxLength={200} />
                  <TextInput label="Город или регион" placeholder="Куда нужна доставка?" maxLength={200} />
                  <Textarea label="Дополнительные условия" placeholder="Объём, частота поставок, требования к качеству…" minRows={3} maxLength={2000} />
                  <Button type="submit" size="md" disabled fullWidth>Поиск появится на следующем этапе</Button>
                  <Text id="search-note" size="xs" c="dimmed">Форма подготовлена для будущего поиска. Введённые данные пока не отправляются и не сохраняются.</Text>
                </Stack>
              </form>
            </Stack>
          </Paper>
          <Paper withBorder p={{ base: 'lg', sm: 'xl' }} radius="lg" component="section" className="results">
            <Group justify="space-between"><Text className="eyebrow">02 / ПОСТАВЩИКИ</Text><Badge color="gray" variant="outline">Нет результатов</Badge></Group>
            <div className="empty-state"><div className="empty-symbol" aria-hidden="true">⌕</div><Title order={2} size="h3">Здесь начнётся ваш выбор</Title><Text c="dimmed" size="sm" mt="sm">После подключения источников здесь появятся поставщики и условия сотрудничества. Сейчас поиск ещё не запущен.</Text></div>
            <Alert color="teal" variant="light" title="Только проверяемые данные">Мы не подменяем результаты демонстрационными компаниями.</Alert>
          </Paper>
        </SimpleGrid>
        <section className="roadmap"><Text className="eyebrow">ЧТО ДАЛЬШЕ</Text><SimpleGrid cols={{ base: 1, sm: 3 }} spacing="xl"><div><Title order={3} size="h4">01. Реальные источники</Title><Text c="dimmed" size="sm">Интеграции с источниками информации о поставщиках.</Text></div><div><Title order={3} size="h4">02. AI-извлечение</Title><Text c="dimmed" size="sm">Структурирование и валидация найденных условий.</Text></div><div><Title order={3} size="h4">03. Сравнение</Title><Text c="dimmed" size="sm">Прозрачные критерии для выбора партнёра.</Text></div></SimpleGrid></section>
      </main>
      <footer className="footer"><Text size="sm" c="dimmed">SupplierAI · Фундамент умных закупок</Text><Group gap="xs" role="status" aria-live="polite"><span className={`status-dot ${status}`} /><Text size="xs">{status === 'checking' ? 'Проверяем backend…' : status === 'online' ? 'Backend доступен · поиск в разработке' : 'Backend недоступен'}</Text><Button variant="subtle" size="compact-xs" onClick={() => setAttempt((value) => value + 1)} disabled={status === 'checking'}>Проверить</Button></Group></footer>
    </Container>
  );
}
