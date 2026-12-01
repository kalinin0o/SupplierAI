const baseUrl = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '');

export async function checkHealth(signal: AbortSignal): Promise<void> {
  const response = await fetch(`${baseUrl}/health`, { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) throw new Error('Backend unavailable');
  const body: unknown = await response.json();
  if (typeof body !== 'object' || body === null || !('status' in body) || body.status !== 'ok'
      || !('service' in body) || body.service !== 'supplierai') {
    throw new Error('Invalid health response');
  }
}
