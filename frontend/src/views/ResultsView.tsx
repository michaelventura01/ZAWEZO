import { useMemo, useState } from 'react';
import { JobCard } from '../components/JobCard';
import { RunPanel } from '../components/RunPanel';
import type { JobMatch, Profile, SearchRun } from '../types';

export function ResultsView({ profiles, jobs, run, minimumScore, onStart, onStop, onReview, onCompose }: {
  profiles: Profile[]; jobs: JobMatch[]; run: SearchRun | null; minimumScore: number;
  onStart: (maxPairs: number) => Promise<void>; onStop: () => Promise<void>;
  onReview: (job: JobMatch, status: 'shortlisted' | 'dismissed' | 'applied') => void;
  onCompose: (job: JobMatch) => void;
}) {
  const [query, setQuery] = useState('');
  const [profileFilter, setProfileFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const visible = useMemo(() => jobs.filter(job => job.score >= minimumScore
    && (!profileFilter || job.profile_id === profileFilter)
    && (!statusFilter || job.review_status === statusFilter)
    && `${job.title} ${job.company} ${job.location} ${job.description}`.toLowerCase().includes(query.toLowerCase())),
  [jobs, minimumScore, profileFilter, statusFilter, query]);
  const totalVisible = jobs.filter(job => job.score >= minimumScore);
  return <section className="page active">
    <div className="heading"><div><div className="eyebrow">DISCOVER · REVIEW · APPLY</div><h1>Job matches</h1><p>Listings from employer career boards and public job feeds, checked against the profile roles you choose. You stay in control of every application.</p></div><span className="run-status">{run?.status || 'ready'}</span></div>
    <RunPanel run={run} onStart={onStart} onStop={onStop} />
    <div className="stats">
      <div className="card stat"><strong>{totalVisible.length}</strong><span>job/profile matches</span></div>
      <div className="card stat"><strong>{totalVisible.filter(job => job.review_status === 'new').length}</strong><span>new to review</span></div>
      <div className="card stat"><strong>{totalVisible.filter(job => job.review_status === 'shortlisted').length}</strong><span>shortlisted</span></div>
      <div className="card stat"><strong>{totalVisible.filter(job => job.review_status === 'applied').length}</strong><span>applications marked submitted</span></div>
    </div>
    <div className="results-head"><h2>Matches</h2><div className="filters">
      <input className="field" value={query} onChange={e => setQuery(e.target.value)} placeholder="Search title, company, skill…" />
      <select className="select" value={profileFilter} onChange={e => setProfileFilter(e.target.value)} aria-label="Filter by CV profile"><option value="">All profiles</option>{profiles.map(profile => <option key={profile.id} value={profile.id}>{profile.label}</option>)}</select>
      <select className="select" value={statusFilter} onChange={e => setStatusFilter(e.target.value)} aria-label="Filter by review status"><option value="">All statuses</option><option value="new">New</option><option value="shortlisted">Shortlisted</option><option value="emailed">Email sent</option><option value="applied">Application submitted</option><option value="dismissed">Dismissed</option></select>
    </div></div>
    <div className="job-list">{visible.length ? visible.map(job => <JobCard key={`${job.id}-${job.profile_id}`} job={job} profile={profiles.find(profile => profile.id === job.profile_id)} onReview={onReview} onCompose={onCompose} />)
      : <div className="card empty"><b>No matching listings</b>Try another profile or search term, or run a fresh search.</div>}</div>
  </section>;
}
