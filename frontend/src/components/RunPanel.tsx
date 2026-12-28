import { useState } from 'react';
import type { SearchRun } from '../types';

const isActive = (run?: SearchRun | null) => !!run && ['queued', 'fetching', 'running', 'stopping'].includes(run.status);

export function RunPanel({ run, onStart, onStop }: {
  run: SearchRun | null;
  onStart: (maxPairs: number) => Promise<void>;
  onStop: () => Promise<void>;
}) {
  const [maxPairs, setMaxPairs] = useState(120);
  const [busy, setBusy] = useState(false);
  const active = isActive(run);
  const progress = run?.total ? Math.min(100, (run.processed / run.total) * 100) : run?.status === 'fetching' ? 8 : 0;
  const start = async () => { setBusy(true); try { await onStart(maxPairs); } finally { setBusy(false); } };
  const stop = async () => { setBusy(true); try { await onStop(); } finally { setBusy(false); } };
  return <div className="card run-panel">
    <div><div className="run-title">Run a search now</div><div className="run-sub">{run?.message || 'Choose roles and enable public job sources in Search setup.'}</div></div>
    <div className="run-controls"><label className="muted" htmlFor="maxPairs">Checks</label>
      <input className="field" type="number" min={1} max={2000} value={maxPairs} onChange={e => setMaxPairs(Number(e.target.value))} aria-label="Maximum job and profile checks" />
      {active ? <button className="btn danger" onClick={stop} disabled={busy || run?.status === 'stopping'}>{run?.status === 'stopping' ? 'Stopping…' : 'Stop'}</button>
        : <button className="btn" onClick={start} disabled={busy}>{busy ? 'Starting…' : 'Start search'}</button>}
    </div>
    <div className="progress-wrap"><div className="progress-meta"><span>{active ? 'Checking live job listings' : run ? run.status === 'completed' ? 'Search finished' : run.status === 'failed' ? 'Search needs setup' : run.status === 'stopped' ? 'Search stopped' : 'No active run' : 'No active run'}</span><span>{run ? `${run.processed} / ${run.total}` : '0 / 0'}</span></div>
      <div className="progress" role="progressbar" aria-valuenow={Math.round(progress)} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${progress}%` }} /></div>
    </div>
  </div>;
}
