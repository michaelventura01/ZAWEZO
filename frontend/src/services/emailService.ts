import { api } from './apiClient';
import type { EmailDraft } from '../types';

export function mailStatus(): Promise<{ connected: boolean }> {
  return api<{ connected: boolean }>('/api/mail/status');
}

export function disconnectMail(): Promise<{ connected: false }> {
  return api<{ connected: false }>('/api/mail', { method: 'DELETE' });
}

export function beginGmailConnection(): void {
  window.location.assign('/auth/google');
}

export function draftApplicationEmail(jobId: string, profileId: string, recipient: string): Promise<EmailDraft> {
  return api<EmailDraft>(`/api/jobs/${jobId}/draft`, {
    method: 'POST', body: JSON.stringify({ profile_id: profileId, recipient }),
  });
}

export function sendApplicationEmail(jobId: string, payload: { profile_id: string; recipient: string; subject: string; body: string }): Promise<{ sent: boolean }> {
  return api<{ sent: boolean }>(`/api/jobs/${jobId}/send`, { method: 'POST', body: JSON.stringify(payload) });
}
