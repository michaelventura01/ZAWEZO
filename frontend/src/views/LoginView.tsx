import { FormEvent, useState } from 'react';
import { KeyRound, UserRound } from 'lucide-react';

export function LoginView({ onLogin }: { onLogin: (username: string, password: string) => Promise<void> }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try { await onLogin(username.trim(), password); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Unable to sign in.'); }
    finally { setSubmitting(false); }
  };

  return <main className="login-shell">
    <section className="login-card" aria-labelledby="login-title">
      <div className="login-brand">
        <span className="login-mark"><img src="/zawezo-dog.svg" alt="" /></span>
        <div><strong>ZAWEZO</strong><small>your next move, clearly</small></div>
      </div>
      <div className="login-intro">
        <span className="eyebrow">PERSONAL WORKSPACE</span>
        <h1 id="login-title">Welcome back</h1>
        <p>Sign in to continue to your job search workspace.</p>
      </div>
      <form onSubmit={submit} className="login-form">
        <label htmlFor="login-username">Username</label>
        <div className="login-input-wrap"><UserRound size={17} aria-hidden="true" /><input id="login-username" autoComplete="username" value={username} onChange={event => setUsername(event.target.value)} required autoFocus /></div>
        <label htmlFor="login-password">Password</label>
        <div className="login-input-wrap"><KeyRound size={17} aria-hidden="true" /><input id="login-password" type="password" autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} required /></div>
        {error && <p className="login-error" role="alert">{error}</p>}
        <button className="btn login-submit" type="submit" disabled={submitting}>{submitting ? 'Signing in…' : 'Sign in'}</button>
      </form>
      <p className="login-footnote">Your sign-in stays private to this device.</p>
    </section>
  </main>;
}
