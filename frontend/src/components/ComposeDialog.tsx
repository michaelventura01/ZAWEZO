import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import type { EmailDraft, JobMatch } from '../types';

export interface ComposeValues { recipient: string; subject: string; body: string }

export function ComposeDialog({ job, draft, mailConnected, loading, onDraft, onSend, onClose }: {
  job: JobMatch | null;
  draft: EmailDraft | null;
  mailConnected: boolean;
  loading: boolean;
  onDraft: (recipient: string) => void;
  onSend: (values: ComposeValues) => Promise<void>;
  onClose: () => void;
}) {
  const [values, setValues] = useState<ComposeValues>({ recipient: '', subject: '', body: '' });
  const [sending, setSending] = useState(false);
  useEffect(() => {
    if (draft) setValues({ recipient: draft.recipient || '', subject: draft.subject || '', body: draft.body || '' });
  }, [draft]);
  if (!job) return null;
  const change = (key: keyof ComposeValues, value: string) => setValues(current => ({ ...current, [key]: value }));
  const send = async () => {
    if (!window.confirm(`Send this email to ${values.recipient}?`)) return;
    setSending(true); try { await onSend(values); } finally { setSending(false); }
  };
  return <div className="modal-back open" role="dialog" aria-modal="true" aria-labelledby="composeTitle" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
    <div className="modal"><div className="modal-head"><div><h2 id="composeTitle">Compose application email</h2><p className="modal-sub">AI draft based only on the selected profile and listing. Review before sending.</p></div><button className="close" onClick={onClose} aria-label="Close"><X /></button></div>
      {loading && <div className="callout">Writing a grounded first draft…</div>}
      {!values.recipient && <div className="callout">No recruiting address was found in the listing. Enter a verified recipient, or use Open application to continue on the employer page.</div>}
      <div className="compose-grid"><label>To<input className="field" type="email" value={values.recipient} onChange={e => change('recipient', e.target.value)} placeholder="Recruiting contact email" /></label>
        <label>Subject<input className="field" value={values.subject} onChange={e => change('subject', e.target.value)} /></label>
        <label>Message<textarea value={values.body} onChange={e => change('body', e.target.value)} /></label></div>
      <div className="modal-actions"><a className="link" href={job.apply_url} target="_blank" rel="noopener noreferrer">Open employer application ↗</a>
        <div className="right"><button className="btn secondary" onClick={() => onDraft(values.recipient)} disabled={loading}>Regenerate draft</button>
          <button className="btn" onClick={send} disabled={!mailConnected || loading || sending || !values.recipient || !values.subject || !values.body}>{sending ? 'Sending…' : 'Send with Gmail'}</button></div></div>
      {!mailConnected && <p className="muted">Connect Gmail before sending.</p>}
    </div>
  </div>;
}
