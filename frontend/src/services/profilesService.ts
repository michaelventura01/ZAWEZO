import { api } from './apiClient';
import type { Profile, Settings } from '../types';

export async function loadProfiles(): Promise<Profile[]> {
  const result = await api<{ profiles: Profile[] }>('/api/profiles');
  return result.profiles;
}

export function loadSettings(): Promise<Settings> {
  return api<Settings>('/api/settings');
}

export function saveSettings(settings: Settings): Promise<{ saved: boolean; board_count: number }> {
  return api<{ saved: boolean; board_count: number }>('/api/settings', { method: 'PUT', body: JSON.stringify(settings) });
}
