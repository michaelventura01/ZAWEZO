import { api } from './apiClient';
import type { JobMatch, ReviewStatus } from '../types';

export function loadJobMatches(profileId = '', status = ''): Promise<JobMatch[]> {
  const params = new URLSearchParams();
  if (profileId) params.set('profile_id', profileId);
  if (status) params.set('status', status);
  return api<JobMatch[]>(`/api/jobs?${params.toString()}`);
}

export function updateMatchStatus(jobId: string, profileId: string, status: ReviewStatus): Promise<{ saved: boolean }> {
  return api<{ saved: boolean }>(`/api/jobs/${jobId}/review?profile_id=${encodeURIComponent(profileId)}`, {
    method: 'PATCH', body: JSON.stringify({ status }),
  });
}

