import { ExternalLink, Mail, Star, X } from 'lucide-react';
import type { JobMatch, Profile } from '../types';

export function JobCard({ job, profile, onReview, onCompose }: {
  job: JobMatch;
  profile?: Profile;
  onReview: (job: JobMatch, status: 'shortlisted' | 'dismissed' | 'applied') => void;
  onCompose: (job: JobMatch) => void;
}) {
  const sourceName: Record<string, string> = { greenhouse: 'Greenhouse', lever: 'Lever', ashby: 'Ashby', smartrecruiters: 'SmartRecruiters', workable: 'Workable', recruitee: 'Recruitee', personio: 'Personio', workday: 'Workday', teamtailor: 'Teamtailor', jobvite: 'Jobvite', icims: 'iCIMS', manual: 'Manual URL', arbeitnow: 'Arbeitnow', remoteok: 'Remote OK', remotive: 'Remotive', jobicy: 'Jobicy', himalayas: 'Himalayas', weworkremotely: 'We Work Remotely', getonboard: 'Get on Board' };
  const sourceLabel = job.source.startsWith('brave:') ? `Web · ${job.source.slice(6)}` : sourceName[job.source] || job.source;
  const descriptionText = typeof DOMParser === 'undefined' ? job.description : new DOMParser().parseFromString(job.description, 'text/html').body.textContent || job.description;
  return <article className="card job">
    <div>
      <h3>{job.title}</h3>
      <div className="job-meta"><b>{job.company}</b><span>{job.location || 'Location not listed'}</span>{job.salary && <span>Salary: {job.salary}</span>}{job.conditions && <span>{job.conditions}</span>}<a className="source-link" href={job.url} target="_blank" rel="noopener noreferrer">Source: {sourceLabel}</a>
        <span>Fetched {new Date(job.fetched_at).toLocaleString()}</span><span className="tag">{job.review_status.replace(/_/g, ' ')}</span></div>
      <div className="job-score"><span className={`score ${job.score < 55 ? 'low' : ''}`}>{job.score}% fit</span><span className="tag">{profile?.label || job.profile_id}</span></div>
      <ul className="reason">{job.reasons.map((reason, index) => <li key={`${index}-${reason}`}>{reason}</li>)}</ul>
      {descriptionText && <details className="job-details"><summary>Job description</summary><div>{descriptionText}</div></details>}
    </div>
    <div className="job-actions">
      <button className="btn secondary" onClick={() => onReview(job, 'shortlisted')}><Star size={14} /> Shortlist</button>
      {job.source !== 'getonboard' && <button className="btn secondary" onClick={() => onCompose(job)}><Mail size={14} /> Compose email</button>}
      <a className="btn" href={job.apply_url} target="_blank" rel="noopener noreferrer">Open application <ExternalLink size={14} /></a>
      <button className="btn secondary" onClick={() => onReview(job, 'applied')}>Mark submitted</button>
      <button className="btn ghost" onClick={() => onReview(job, 'dismissed')}><X size={14} /> Dismiss</button>
    </div>
  </article>;
}
