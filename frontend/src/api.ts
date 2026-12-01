const baseUrl = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '');

export const CATEGORIES = [
  { value: 'meat', label: 'Мясо' }, { value: 'dairy', label: 'Молочная продукция' },
  { value: 'produce', label: 'Овощи и фрукты' }, { value: 'grocery', label: 'Бакалея' },
] as const;
export type Category = typeof CATEGORIES[number]['value'];
export interface Supplier {
  source_id: string; source_categories: string[]; store_type: string | null;
  name: string; category: Category; city: string; phone: string | null; website: string | null;
  address: string | null; source_url: string; relevance_score: number; relevance_reasons: string[];
  category_match: 'rubric' | 'name' | 'unconfirmed'; price: string | null;
  min_order_quantity: string | null; certificates: string | null; delivery: string | null;
}
export interface SearchResult { suppliers: Supplier[]; total: number; truncated: boolean; warnings: string[] }

export const NOTE_KEYS = ['minimum_order', 'approximate_price', 'certificates', 'delivery_terms', 'service_region', 'comment'] as const;
export type NoteKey = typeof NOTE_KEYS[number];
export type NoteValues = Record<NoteKey, string | null>;
export interface SupplierNotes extends NoteValues {
  id: string | null; supplier_id: string; created_at: string | null; updated_at: string | null;
}

async function notesRequest(supplierId: string, init: RequestInit, signal?: AbortSignal): Promise<SupplierNotes> {
  const requestSignal = signal ? AbortSignal.any([signal, AbortSignal.timeout(10000)]) : AbortSignal.timeout(10000);
  try {
    const response = await fetch(`${baseUrl}/suppliers/${encodeURIComponent(supplierId)}/notes`, {
      ...init, signal: requestSignal, cache: 'no-store', headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    });
    if (!response.ok) {
      let message = response.status === 422 ? 'Проверьте длину и формат полей.' : 'Не удалось загрузить или сохранить заметки. Повторите позже.';
      if (response.status !== 422) {
        try { const body = await response.json(); if (typeof body?.error?.message === 'string') message = body.error.message; } catch { /* Proxy may return HTML. */ }
      }
      throw new Error(message);
    }
    const body = await response.json();
    if (!body || body.supplier_id !== supplierId || NOTE_KEYS.some(key => body[key] !== null && typeof body[key] !== 'string')) {
      throw new Error('Сервер вернул некорректные данные заметки.');
    }
    return body as SupplierNotes;
  } catch (reason) {
    if (requestSignal.aborted && !signal?.aborted) throw new Error('Сервер не ответил вовремя. Повторите попытку.');
    if (reason instanceof TypeError) throw new Error('Нет соединения с сервером. Проверьте подключение и повторите попытку.');
    throw reason;
  }
}

export function getSupplierNotes(supplierId: string, signal?: AbortSignal): Promise<SupplierNotes> {
  return notesRequest(supplierId, { method: 'GET' }, signal);
}

export function putSupplierNotes(supplierId: string, values: NoteValues, signal?: AbortSignal): Promise<SupplierNotes> {
  return notesRequest(supplierId, { method: 'PUT', body: JSON.stringify(values) }, signal);
}

export async function searchSuppliers(category: Category, signal: AbortSignal): Promise<SearchResult> {
  const query = new URLSearchParams({ category, city: 'Москва' });
  const response = await fetch(`${baseUrl}/suppliers/search?${query}`, { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) {
    let message = response.status === 504 ? 'Источник не успел ответить. Попробуйте позже.' : 'Не удалось выполнить поиск. Попробуйте позже.';
    try { const body = await response.json(); if (typeof body?.error?.message === 'string') message = body.error.message; } catch { /* Proxy may return HTML. */ }
    throw new Error(message);
  }
  const body: unknown = await response.json();
  if (!body || typeof body !== 'object' || !('suppliers' in body) || !Array.isArray(body.suppliers)
      || !('total' in body) || typeof body.total !== 'number' || body.total !== body.suppliers.length
      || !('warnings' in body) || !Array.isArray(body.warnings)) throw new Error('Backend вернул некорректную выдачу.');
  return body as SearchResult;
}

export async function checkHealth(signal: AbortSignal): Promise<void> {
  const response = await fetch(`${baseUrl}/health`, { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) throw new Error('Backend unavailable');
  const body: unknown = await response.json();
  if (typeof body !== 'object' || body === null || !('status' in body) || body.status !== 'ok'
      || !('service' in body) || body.service !== 'supplierai') {
    throw new Error('Invalid health response');
  }
}
