// [P4] Your hands: live letter -> growing sentence -> word suggestions -> Speak / Clear.
import { useEffect, useState } from 'react';
import { useStore, toast } from '../state/store.js';
import * as API from '../api/endpoints.js';
import { useT } from '../i18n/index.js';

export default function SignComposer() {
  const t = useT();
  const { sign, device, sessionId, turnId } = useStore();
  const [draft, setDraft] = useState('');
  const [running, setRunning] = useState(false);
  useEffect(() => setDraft(sign.text), [sign.text]);

  const fail = (e) => toast({ kind: 'error', text: e.message });
  const start = () => API.sign.start({ stream_url: device.stream_url }).then(() => setRunning(true)).catch(fail);
  const stop = () => API.sign.stop().then(() => setRunning(false)).catch(fail);
  const clear = () => API.sign.clear().then(() => setDraft('')).catch(fail);
  const speak = () => API.sign.commit({ session_id: sessionId, text: draft, turn_id: turnId })
    .then(() => API.sign.clear()).then(() => setDraft('')).catch(fail);
  const pick = (w) => setDraft((d) => (d.replace(/\S*$/, '') + w + ' ').trimStart());

  return (
    <section id="sign-composer" className="card stack">
      <div className="row between">
        <h2 style={{ margin: 0 }}><span className="dot hand" /> {t('sign.title')}</h2>
        {running
          ? <button className="btn sm" onClick={stop}>{t('sign.stop')}</button>
          : <button className="btn sm hand" disabled={!device.online} onClick={start}>📷 {t('sign.start')}</button>}
      </div>
      <div className="composer">
        <div className="letter" aria-live="polite">
          {sign.letter || '·'}
          {sign.letter && <small>{Math.round(sign.confidence * 100)}%</small>}
        </div>
        <div className="stack">
          <textarea value={draft} placeholder={t('sign.hint')} onChange={(e) => setDraft(e.target.value)} />
          <div className="row">
            {sign.suggestions.map((w) => <button key={w} className="chip" onClick={() => pick(w)}>{w}</button>)}
          </div>
          <div className="row">
            <button className="btn hand" disabled={!draft.trim()} onClick={speak}>🔊 {t('sign.speak')}</button>
            <button className="btn ghost" onClick={clear}>{t('sign.clear')}</button>
          </div>
        </div>
      </div>
    </section>
  );
}
