import { useEffect } from 'react';
import { NavLink, Route, Routes } from 'react-router-dom';
import Logo from './components/Logo.jsx';
import Toasts from './components/Toast.jsx';
import DeviceStatus from './components/DeviceStatus.jsx';
import { LANGS, setLang, useT } from './i18n/index.js';
import { setState, toast } from './state/store.js';
import { connectDashboard } from './api/ws.js';
import * as API from './api/endpoints.js';
import Live from './pages/Live.jsx';
import Onboarding from './pages/Onboarding.jsx';
import Contexts from './pages/Contexts.jsx';
import ContextEditor from './pages/ContextEditor.jsx';
import Profile from './pages/Profile.jsx';
import ContactsPersona from './pages/ContactsPersona.jsx';
import History from './pages/History.jsx';
import Review from './pages/Review.jsx';
import Settings from './pages/Settings.jsx';
import Debug from './pages/Debug.jsx';

const NAV = [
  ['/', 'nav.live'], ['/contexts', 'nav.contexts'], ['/profile', 'nav.profile'], ['/people', 'nav.people'],
  ['/history', 'nav.history'], ['/review', 'nav.review'], ['/settings', 'nav.settings'], ['/debug', 'nav.debug'],
];

// One session + one dashboard WebSocket for the whole app.
function useSession() {
  useEffect(() => {
    let off = () => {}, sid;
    (async () => {
      try {
        const ctx = await API.contexts.active().catch(() => null);
        if (ctx?.context_id) setState({ context: ctx });
        sid = (await API.sessions.create({ context_id: ctx?.context_id ?? null })).session_id;
        setState({ sessionId: sid });
        off = connectDashboard(sid);
        API.device.status().then((d) => setState({ device: d })).catch(() => {});
      } catch (e) { toast({ kind: 'error', text: e.message }); }
    })();
    return () => { off(); if (sid) API.sessions.end(sid).catch(() => {}); };
  }, []);
}

export default function App() {
  const t = useT();
  useSession();
  return (
    <div className="shell">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <Logo />
          <span><b>Sign<i>2</i>Speech</b><small>{t('app.tagline')}</small></span>
        </NavLink>
        <DeviceStatus compact />
        <div className="langs" role="group" aria-label="Language">
          {LANGS.map((l) => (
            <button key={l.id} aria-pressed={t.lang === l.id} onClick={() => setLang(l.id)}>{l.label}</button>
          ))}
        </div>
      </header>
      <nav className="tabs" aria-label="Main">
        {NAV.map(([to, k]) => <NavLink key={to} to={to} end={to === '/'}>{t(k)}</NavLink>)}
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<Live />} />
          <Route path="/onboarding" element={<Onboarding />} />
          <Route path="/contexts" element={<Contexts />} />
          <Route path="/contexts/:id" element={<ContextEditor />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/people" element={<ContactsPersona />} />
          <Route path="/history" element={<History />} />
          <Route path="/review" element={<Review />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/debug" element={<Debug />} />
        </Routes>
      </main>
      <Toasts />
    </div>
  );
}
