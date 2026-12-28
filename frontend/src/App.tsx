import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, BriefcaseBusiness, LogOut } from 'lucide-react';
import { ComposeDialog } from './components/ComposeDialog';
import type { ComposeValues } from './components/ComposeDialog';
import { Notice } from './components/Notice';
import { Sidebar } from './components/Sidebar';
import { EmailView } from './views/EmailView';
import { ResultsView } from './views/ResultsView';
import { SetupView } from './views/SetupView';
import { LoginView } from './views/LoginView';
import { authStatus, signIn, signOut } from './services/apiClient';
import { beginGmailConnection, disconnectMail, mailStatus, draftApplicationEmail, sendApplicationEmail } from './services/emailService';
import { loadJobMatches, updateMatchStatus } from './services/jobResultsService';
import { getLatestSearchRun, startSearch, stopSearch } from './services/scraperService';
import { loadProfiles, loadSettings, saveSettings } from './services/profilesService';
import type { EmailDraft, JobMatch, PageName, Profile, SearchRun, Settings } from './types';
import './styles.css';

const emptySettings: Settings = { enabled_profiles: [], boards: [], minimum_score: 55 };

export default function App() {
  const [authenticated, setAuthenticated] = useState<boolean | null>(null);
  const [loginRequired, setLoginRequired] = useState(false);
  const [authLoadError, setAuthLoadError] = useState('');
  const [page, setPage] = useState<PageName>('results');
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [settings, setSettings] = useState<Settings>(emptySettings);
  const [jobs, setJobs] = useState<JobMatch[]>([]);
  const [run, setRun] = useState<SearchRun | null>(null);
  const [mailConnected, setMailConnected] = useState(false);
  const [notice, setNotice] = useState('');
  const [composeJob, setComposeJob] = useState<JobMatch | null>(null);
  const [draft, setDraft] = useState<EmailDraft | null>(null);
  const [draftLoading, setDraftLoading] = useState(false);
  const previousRunStatus = useRef('');

  useEffect(() => {
    authStatus().then(status => { setLoginRequired(status.login_required); setAuthenticated(status.authenticated); }).catch(error => {
      setAuthLoadError(String(error));
    });
  }, []);

  const refreshJobs = async () => setJobs(await loadJobMatches());
  const refreshRun = async () => {
    const fresh = await getLatestSearchRun();
    setRun(fresh);
    if (fresh && fresh.status !== previousRunStatus.current) {
      const finished = ['completed', 'failed', 'stopped'].includes(fresh.status);
      previousRunStatus.current = fresh.status;
      if (finished) {
        await refreshJobs();
        if (fresh.status === 'completed') setNotice(fresh.message);
      }
    }
  };

  useEffect(() => {
    if (authenticated !== true) return;
    let disposed = false;
    Promise.all([loadProfiles(), loadSettings(), getLatestSearchRun(), mailStatus()]).then(([roleData, config, latest, mail]) => {
      if (disposed) return;
      setProfiles(roleData);
      setSettings(config);
      setRun(latest);
      previousRunStatus.current = latest?.status || '';
      setMailConnected(mail.connected);
    }).catch(error => setNotice(String(error)));
    loadJobMatches().then(data => { if (!disposed) setJobs(data); }).catch(error => setNotice(String(error)));
    const timer = window.setInterval(() => { refreshRun().catch(() => undefined); }, 1000);
    const onHash = () => {
      if (window.location.hash === '#mail-connected') {
        setPage('mail');
        mailStatus().then(status => setMailConnected(status.connected)).catch(error => setNotice(String(error)));
        window.history.replaceState(null, '', '/');
        setNotice('Gmail connected.');
      }
    };
    window.addEventListener('hashchange', onHash);
    onHash();
    return () => { disposed = true; window.clearInterval(timer); window.removeEventListener('hashchange', onHash); };
    // App boot only; polling is intentionally handled by the timer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authenticated]);

  const onLogin = async (username: string, password: string) => {
    await signIn(username, password);
    setAuthLoadError('');
    setAuthenticated(true);
  };
  const onLogout = async () => {
    try { await signOut(); setAuthenticated(false); }
    catch (error) { setNotice(String(error)); }
  };

  const onSaveSettings = async (next: Settings) => {
    await saveSettings(next);
    setSettings(next);
    setProfiles(current => current.map(profile => ({ ...profile, enabled: next.enabled_profiles.includes(profile.id) })));
    setNotice('Search setup saved.');
  };
  const onStart = async (maxPairs: number) => {
    try { const result = await startSearch(maxPairs); await refreshRun(); setNotice(`Search ${result.id} started.`); }
    catch (error) { setNotice((error as Error).message); }
  };
  const onStop = async () => {
    if (!run) return;
    try { await stopSearch(run.id); await refreshRun(); setNotice('Stopping after the current check…'); }
    catch (error) { setNotice((error as Error).message); }
  };
  const onReview = async (job: JobMatch, status: 'shortlisted' | 'dismissed' | 'applied') => {
    try { await updateMatchStatus(job.id, job.profile_id, status); await refreshJobs(); }
    catch (error) { setNotice((error as Error).message); }
  };
  const onCompose = async (job: JobMatch) => {
    setComposeJob(job);
    setDraft(null);
    setDraftLoading(true);
    try { setDraft(await draftApplicationEmail(job.id, job.profile_id, job.email)); }
    catch (error) { setNotice((error as Error).message); }
    finally { setDraftLoading(false); }
  };
  const onRegenerateDraft = async (recipient: string) => {
    if (!composeJob) return;
    setDraftLoading(true);
    try { setDraft(await draftApplicationEmail(composeJob.id, composeJob.profile_id, recipient)); }
    catch (error) { setNotice((error as Error).message); }
    finally { setDraftLoading(false); }
  };
  const onSend = async (values: ComposeValues) => {
    if (!composeJob) return;
    try {
      await sendApplicationEmail(composeJob.id, { profile_id: composeJob.profile_id, ...values });
      setComposeJob(null);
      setNotice('Gmail accepted the message. Mark the application submitted after completing the employer form.');
      await refreshJobs();
    } catch (error) { setNotice((error as Error).message); }
  };
  const onDisconnectMail = async () => {
    try { await disconnectMail(); setMailConnected(false); setNotice('Gmail disconnected.'); }
    catch (error) { setNotice((error as Error).message); }
  };

  if (authenticated === null) return <main className="login-shell"><div className="login-loading">{authLoadError || 'Loading ZAWEZO…'}</div></main>;
  if (!authenticated) return <LoginView onLogin={onLogin} />;

  return <div className="layout">
    <Sidebar active={page} onNavigate={setPage} />
    <main className="main">
      <header className="top"><span className="top-label">PERSONAL WORKSPACE&nbsp; / &nbsp;JOB SEARCH</span>
        <div className="top-actions"><button className="mail-state" onClick={() => setPage('mail')}><i className={`dot ${mailConnected ? 'ok' : ''}`} />{mailConnected ? <><CheckCircle2 size={14} /> Gmail connected</> : <><BriefcaseBusiness size={14} /> Gmail not connected</>}</button>{loginRequired && <button className="signout" onClick={onLogout}><LogOut size={15} />Sign out</button>}</div>
      </header>
      <div className="content">
        {page === 'results' && <ResultsView profiles={profiles} jobs={jobs} run={run} minimumScore={settings.minimum_score} onStart={onStart} onStop={onStop} onReview={onReview} onCompose={onCompose} />}
        {page === 'settings' && <SetupView profiles={profiles} settings={settings} onSave={onSaveSettings} />}
        {page === 'mail' && <EmailView connected={mailConnected} onConnect={beginGmailConnection} onDisconnect={onDisconnectMail} />}
      </div>
    </main>
    <ComposeDialog job={composeJob} draft={draft} mailConnected={mailConnected} loading={draftLoading}
      onDraft={onRegenerateDraft} onSend={onSend} onClose={() => setComposeJob(null)} />
    <Notice message={notice} onClose={() => setNotice('')} />
  </div>;
}
