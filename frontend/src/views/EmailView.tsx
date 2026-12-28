import { Link2Off, MailCheck } from 'lucide-react';

export function EmailView({ connected, onConnect, onDisconnect }: { connected: boolean; onConnect: () => void; onDisconnect: () => Promise<void> }) {
  return <section className="page active">
    <div className="heading"><div><div className="eyebrow">YOUR ACCOUNT · YOUR SEND BUTTON</div><h1>Email connection</h1><p>Connect Gmail so a reviewed application email can be sent from your account. ZAWEZO requests permission to send mail only.</p></div></div>
    <section className="card mail-card"><h2>{connected ? 'Gmail is connected' : 'Gmail is not connected'}</h2>
      <p>{connected ? 'You can send a reviewed application email through your Google account.' : 'Connect your Google account using OAuth. Drafts stay editable, and sending requires a separate click in the review window.'}</p>
      <div className="callout">The Gmail refresh token is encrypted in MongoDB. Set a persistent TOKEN_ENCRYPTION_KEY before connecting. For a public server, use HTTPS, APP_PASSWORD, and production OAuth redirect settings.</div>
      {connected ? <button className="btn danger" onClick={onDisconnect}><Link2Off size={15} /> Disconnect Gmail</button> : <button className="btn" onClick={onConnect}><MailCheck size={15} /> Connect Gmail</button>}
    </section>
    <section className="card mail-card" style={{ marginTop: 14 }}><h2>Application flow</h2><p>For a listing with a recruiting email, create a profile-grounded draft, review it, edit it, and send it with Gmail. If the employer provides an application form, Open application takes you there. ZAWEZO does not submit forms, bypass CAPTCHA, or claim an application was sent unless Gmail confirms the email.</p></section>
  </section>;
}
