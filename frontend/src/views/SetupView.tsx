import { useEffect, useState } from 'react';
import { Trash2 } from 'lucide-react';
import type { Board, Profile, Provider, Settings } from '../types';

const providers: Array<{ id: Provider; label: string }> = [
  { id: 'greenhouse', label: 'Greenhouse' }, { id: 'lever', label: 'Lever' }, { id: 'ashby', label: 'Ashby' },
  { id: 'smartrecruiters', label: 'SmartRecruiters' }, { id: 'workable', label: 'Workable' },
  { id: 'recruitee', label: 'Recruitee' }, { id: 'personio', label: 'Personio' },
  { id: 'workday', label: 'Workday (public URL)' }, { id: 'teamtailor', label: 'Teamtailor (public URL)' },
  { id: 'jobvite', label: 'Jobvite (public URL)' }, { id: 'icims', label: 'iCIMS (public URL)' },
  { id: 'manual', label: 'Manual public URL' },
  { id: 'arbeitnow', label: 'Arbeitnow' }, { id: 'remoteok', label: 'Remote OK' }, { id: 'remotive', label: 'Remotive' },
  { id: 'jobicy', label: 'Jobicy (LATAM + worldwide)' }, { id: 'himalayas', label: 'Himalayas (worldwide remote)' },
  { id: 'weworkremotely', label: 'We Work Remotely' }, { id: 'getonboard', label: 'Get on Board (Latin America)' },
];
const employerBoard = (provider: Provider) => ['greenhouse', 'lever', 'ashby', 'smartrecruiters', 'workable', 'recruitee', 'personio', 'workday', 'teamtailor', 'jobvite', 'icims', 'manual'].includes(provider);
const publicUrlBoard = (provider: Provider) => ['workday', 'teamtailor', 'jobvite', 'icims', 'manual'].includes(provider);
const publicFeeds: Provider[] = ['arbeitnow', 'remoteok', 'remotive', 'jobicy', 'himalayas', 'weworkremotely', 'getonboard'];

export function SetupView({ profiles, settings, onSave }: {
  profiles: Profile[]; settings: Settings; onSave: (settings: Settings) => Promise<void>;
}) {
  const [selected, setSelected] = useState(settings.enabled_profiles);
  const [boards, setBoards] = useState(settings.boards);
  const [score, setScore] = useState(settings.minimum_score);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    setSelected(settings.enabled_profiles);
    setBoards(settings.boards);
    setScore(settings.minimum_score);
  }, [settings]);
  const toggle = (id: string) => setSelected(current => current.includes(id) ? current.filter(item => item !== id) : [...current, id]);
  const patchBoard = (index: number, patch: Partial<Board>) => setBoards(current => current.map((board, i) => i === index ? { ...board, ...patch } : board));
  const save = async () => { setSaving(true); try { await onSave({ enabled_profiles: selected, boards: boards.filter(board => employerBoard(board.provider) ? board.company.trim() : true), minimum_score: score }); } finally { setSaving(false); } };
  return <section className="page active">
    <div className="heading"><div><div className="eyebrow">PERSONALIZE YOUR SEARCH</div><h1>Search setup</h1><p>Pick profile roles and enable public job feeds or employer career boards. Sources run manually, then listings are scored against your profiles.</p></div><button className="btn" onClick={save} disabled={saving}>{saving ? 'Saving…' : 'Save setup'}</button></div>
    <div className="settings-grid">
      <section className="card panel"><h2>Profile roles</h2><p>Read live from your PROFILE_CV data: English labels, summaries, focus tags, and linked skills. Personal contact fields are omitted.</p>
        <div className="profile-list">{profiles.map(profile => <label className="profile-option" key={profile.id}><input type="checkbox" checked={selected.includes(profile.id)} onChange={() => toggle(profile.id)} />
          <span><strong>{profile.label}</strong><small>{profile.status.replace(/_/g, ' ')} · {profile.focus_tags.slice(0, 3).join(', ')}</small></span></label>)}</div>
        <div className="setting-footer"><label className="muted" htmlFor="minimumScore">Minimum match score shown</label><input className="field" id="minimumScore" type="number" min={0} max={100} value={score} onChange={e => setScore(Number(e.target.value))} /></div>
      </section>
      <section className="card panel"><h2>Job sources</h2><p>Choose public job feeds, employer boards, or add a public careers URL manually. ATS boards use a company slug unless the source asks for a URL.</p>
        <div>{boards.map((board, index) => <div className={`board-row${employerBoard(board.provider) ? ' with-company' : ''}`} key={`${index}-${board.provider}`}>
          <select className="select" value={board.provider} onChange={e => patchBoard(index, { provider: e.target.value as Provider, company: '' })} aria-label="Job source">{providers.map(provider => <option key={provider.id} value={provider.id}>{provider.label}</option>)}</select>
          {employerBoard(board.provider) && <input className="field" value={board.company} onChange={e => patchBoard(index, { company: e.target.value })} placeholder={publicUrlBoard(board.provider) ? 'https://company.example/careers' : board.provider === 'workable' ? 'Workable subdomain' : board.provider === 'personio' ? 'Personio company subdomain' : 'company board slug'} aria-label={publicUrlBoard(board.provider) ? 'Public careers URL' : 'Company board identifier'} />}
          <button className="btn danger board-remove" onClick={() => setBoards(current => current.filter((_, i) => index !== i))} aria-label="Remove board"><Trash2 size={14} /></button>
        </div>)}</div>
        <button className="btn secondary setup-action" onClick={() => setBoards(current => [...current, { provider: 'greenhouse', company: '' }])}>Add board</button>
        <button className="btn secondary setup-action" onClick={() => setBoards(current => {
          const enabled = new Set(current.map(board => board.provider));
          return [...current, ...publicFeeds.filter(provider => !enabled.has(provider)).map(provider => ({ provider, company: '' }))];
        })}>Add feeds</button>
        <button className="btn secondary setup-action" onClick={() => setBoards(current => [...current, { provider: 'manual', company: '' }])}>Add manually</button>
        <div className="callout">Jobicy is configured for Latin America and worldwide-eligible remote listings. Other remote feeds can have country restrictions; check each listing before applying.</div>
        <div className="callout">Recruitee and Personio read their public job feeds. Workday, Teamtailor, Jobvite, iCIMS, and Manual URL use a public careers page URL; extraction works when the page exposes Schema.org JobPosting data. Vendor API credentials are not requested here.</div>
        <div className="callout">Get on Board searches its Latin American tech listings. Its listings link back to Get on Board, and applications for those jobs must be submitted there.</div>
        <div className="callout">LinkedIn jobs are not collected automatically because LinkedIn prohibits unauthorized automated scraping. Search LinkedIn directly in your browser; add an employer’s public ATS board here when available.</div>
      </section>
    </div>
  </section>;
}
