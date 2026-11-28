import { useState } from 'react';
import { useStore, setState, toast } from '../state/store.js';
import * as API from '../api/endpoints.js';
import { useT } from '../i18n/index.js';
import SuggestionCard from '../components/SuggestionCard.jsx';
import EditReplyDialog from '../components/EditReplyDialog.jsx';
import ContextBanner from '../components/ContextBanner.jsx';
import EnableSound from '../components/EnableSound.jsx';
import SignComposer from '../components/SignComposer.jsx';
import DeviceStatus from '../components/DeviceStatus.jsx';
import WaveBars from '../components/WaveBars.jsx';

// Two sides of one conversation: what they said (voice, teal) and what you can say (hands, saffron).
export default function Live() {
  const t = useT();
  const s = useStore();
  const [q, setQ] = useState('');
  const [editing, setEditing] = useState(null);
  const [hidden, setHidden] = useState([]);
  const [busy, setBusy] = useState(false);
  const fail = (e) => toast({ kind: 'error', text: e.message });

  const ask = (e) => {
    e.preventDefault();
    if (!q.trim() || !s.sessionId) return;
    setHidden([]);
    API.sessions.question(s.sessionId, { text: q.trim(), language: 'en' }).then(() => setQ('')).catch(fail);
  };
  const choose = async (action, sug, final_text) => {
    setBusy(true);
    try {
      await API.turns.choice(s.turnId, { action, suggestion_id: sug?.suggestion_id, final_text });
      if (action === 'accept' || action === 'edit') setState({ chosen: { action, id: sug.suggestion_id } });
      else if (action === 'sign_myself') document.getElementById('sign-composer')?.scrollIntoView({ behavior: 'smooth' });
      else setHidden((h) => [...h, sug.suggestion_id]);
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const visible = s.suggestions.filter((x) => !hidden.includes(x.suggestion_id));
  return (
    <div className="stack">
      <ContextBanner />
      {s.emergency && <div className="emergency-banner">🚨 {t('live.emergencyOn')}: {s.emergency.text}</div>}
      <div className="row between">
        <DeviceStatus />
        <div className="row">
          {s.latencyMs != null && <span className="badge">⏱ {(s.latencyMs / 1000).toFixed(1)} s</span>}
          <EnableSound />
        </div>
      </div>

      <div className="stage">
        <section className="side">
          <h2><span className="dot voice" /> {t('live.theySaid')}</h2>
          <div className={'bubble voice' + (s.transcript ? '' : ' muted-b')}>
            {s.transcript ? s.transcript.text : t('live.waiting')}
          </div>
          <WaveBars active={s.device.mic_on && !s.transcript} />
          {s.transcript?.hypotheses?.length > 1 && (
            <p className="small muted">also heard: {s.transcript.hypotheses.slice(1).map((h) => h.text).join(' · ')}</p>
          )}
          <form className="ask" onSubmit={ask}>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('live.typeQuestion')} aria-label={t('live.typeQuestion')} />
            <button className="btn voice" type="submit">{t('live.ask')}</button>
          </form>
        </section>

        <div className="bridge" aria-hidden="true" />

        <section className="side">
          <h2><span className="dot hand" /> {t('live.youSay')}</h2>
          {visible.map((x) => (
            <SuggestionCard key={x.suggestion_id} s={x} busy={busy}
              dim={s.chosen && s.chosen.id !== x.suggestion_id}
              onAccept={() => choose('accept', x)}
              onEdit={() => setEditing(x)}
              onIgnore={() => choose('ignore', x)}
              onNotRelevant={() => choose('not_relevant', x)} />
          ))}
          {s.signMyself && (
            <button className="btn" onClick={() => choose('sign_myself')}>✋ {t('card.signMyself')}</button>
          )}
          <p className="small muted" style={{ marginTop: 12 }}>{t('live.nothingSpoken')}</p>
        </section>
      </div>

      <SignComposer />
      <button className="btn danger sos" onClick={() => API.emergency.trigger({ session_id: s.sessionId }).catch(fail)}>🚨 {t('live.sos')}</button>
      {editing && (
        <EditReplyDialog initial={editing.text} onCancel={() => setEditing(null)}
          onSave={(text) => { choose('edit', editing, text); setEditing(null); }} />
      )}
    </div>
  );
}
