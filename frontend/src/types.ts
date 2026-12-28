export type PageName = 'results' | 'settings' | 'mail';
export type Provider = 'greenhouse' | 'lever' | 'ashby' | 'smartrecruiters' | 'workable' | 'recruitee' | 'personio' | 'workday' | 'teamtailor' | 'jobvite' | 'icims' | 'manual' | 'arbeitnow' | 'remoteok' | 'remotive' | 'jobicy' | 'himalayas' | 'weworkremotely' | 'getonboard';
export type ReviewStatus = 'new' | 'shortlisted' | 'dismissed' | 'emailed' | 'applied';

export interface Profile {
  id: string;
  label: string;
  summary: string;
  status: string;
  focus_tags: string[];
  tools: string[];
  enabled: boolean;
}

export interface Board {
  provider: Provider;
  company: string;
}

export interface Settings {
  enabled_profiles: string[];
  boards: Board[];
  minimum_score: number;
}

export interface SearchRun {
  id: string;
  status: string;
  processed: number;
  total: number;
  found: number;
  message: string;
  started_at: string;
  finished_at?: string | null;
}

export interface JobMatch {
  id: string;
  source: string;
  source_id: string;
  title: string;
  company: string;
  location: string;
  salary?: string;
  conditions?: string;
  url: string;
  apply_url: string;
  description: string;
  email: string;
  posted_at: string;
  fetched_at: string;
  profile_id: string;
  score: number;
  reasons: string[];
  review_status: ReviewStatus;
}

export interface EmailDraft {
  recipient: string;
  subject: string;
  body: string;
  apply_url: string;
}
