import { BriefcaseBusiness, ClipboardList, Mail } from 'lucide-react';
import type { PageName } from '../types';

const items: Array<{ id: PageName; label: string; Icon: typeof BriefcaseBusiness }> = [
  { id: 'results', label: 'Results', Icon: BriefcaseBusiness },
  { id: 'settings', label: 'Search setup', Icon: ClipboardList },
  { id: 'mail', label: 'Email', Icon: Mail },
];

export function Sidebar({ active, onNavigate }: { active: PageName; onNavigate: (page: PageName) => void }) {
  return <aside className="side">
    <div className="brand"><div className="brand-mark"><img src="/zawezo-dog.svg" alt="" /></div><div><strong>ZAWEZO</strong><small>your next move, clearly</small></div></div>
    <nav className="nav" aria-label="Main navigation">
      {items.map(({ id, label, Icon }) => <button key={id} className={active === id ? 'active' : ''} onClick={() => onNavigate(id)}>
        <span className="ico"><Icon size={17} /></span><span className="nav-label">{label}</span>
      </button>)}
    </nav>
    <div className="side-note"><b>Human in the loop</b>Listings are checked against your selected CV profiles. You review each match and approve each email before it is sent.</div>
  </aside>;
}
