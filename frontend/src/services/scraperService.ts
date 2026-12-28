import { api } from './apiClient';
import type { SearchRun } from '../types';

export async function getLatestSearchRun(): Promise<SearchRun | null> {
  return api<SearchRun | null>('/api/runs/latest');
}

export async function startSearch(maxPairs: number): Promise<{ id: string }> {
  return api<{ id: string }>('/api/runs', { method: 'POST', body: JSON.stringify({ max_pairs: maxPairs }) });
}

export function stopSearch(runId: string): Promise<{ ok: boolean }> {
  return api<{ ok: boolean }>(`/api/runs/${runId}/stop`, { method: 'POST' });
}
