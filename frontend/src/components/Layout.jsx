import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { ArrowUpRight, ChefHat, CircleUserRound, LogOut, MessageCircle, Settings2, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';

export function Brand({ compact = false }) {
  return <Link className={`brand ${compact ? 'brand-compact' : ''}`} to="/" aria-label="Twiggy Genie home">
    <span className="brand-mark"><Sparkles size={19} strokeWidth={1.8} /></span>
    {!compact && <span className="brand-copy"><strong>twiggy</strong><small>GENIE</small></span>}
  </Link>;
}

export function AppShell() {
  const { profile, signOut } = useAuth();
  const navigate = useNavigate();
  const leave = async () => { await signOut(); navigate('/login'); };
  return <div className="app-frame">
    <aside className="side-rail">
      <Brand />
      <div className="rail-label">YOUR TABLE</div>
      <nav className="rail-nav" aria-label="Main navigation">
        <NavLink to="/" end><MessageCircle size={18} /> <span>Ask the Genie</span></NavLink>
        <NavLink to="/profile"><Settings2 size={18} /> <span>Preferences</span></NavLink>
      </nav>
      <div className="rail-spacer" />
      <div className="profile-chip">
        <span className="avatar"><CircleUserRound size={19} /></span>
        <span className="profile-chip-copy"><strong>{profile?.name || 'Your profile'}</strong><small>{profile?.city || 'Set your city'}</small></span>
      </div>
      <button className="rail-logout" onClick={leave}><LogOut size={16} /> Sign out</button>
      <div className="rail-note"><span className="tiny-leaf">✳</span> Good food, considered.</div>
    </aside>
    <header className="mobile-topbar">
      <Brand compact />
      <span className="mobile-location"><span className="online-dot" />{profile?.city || 'Your city'}</span>
      <NavLink className="mobile-profile-link" to="/profile" aria-label="Preferences"><CircleUserRound size={19} /></NavLink>
      <button className="mobile-signout" onClick={leave} aria-label="Sign out" title="Sign out"><LogOut size={17} /></button>
    </header>
    <main className="main-stage"><Outlet /></main>
  </div>;
}

export function PageLoader({ label = 'Loading' }) {
  return <main className="page-loader"><span className="loader-orbit"><Sparkles size={22} /></span><span>{label}</span></main>;
}

export function PageHeading({ eyebrow, title, detail, action }) {
  return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{detail && <p>{detail}</p>}</div>{action}</div>;
}

export function StatusPill({ children, tone = 'neutral' }) {
  return <span className={`status-pill status-${tone}`}><i />{children}</span>;
}

export function EmptyState({ icon: Icon = ChefHat, title, detail, action }) {
  return <div className="empty-state"><span className="empty-icon"><Icon size={22} /></span><h3>{title}</h3><p>{detail}</p>{action}</div>;
}

export function Toast({ children, tone = 'error', onClose }) {
  if (!children) return null;
  return <div className={`toast toast-${tone}`} role={tone === 'error' ? 'alert' : 'status'}><span>{children}</span><button aria-label="Dismiss message" onClick={onClose}>×</button></div>;
}

export function InlineLink({ to, children }) {
  return <Link className="inline-link" to={to}>{children}<ArrowUpRight size={14} /></Link>;
}
