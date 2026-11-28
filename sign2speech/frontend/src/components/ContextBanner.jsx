import { useEffect, useState } from 'react';
import { useStore, toast } from '../state/store.js';
import * as API from '../api/endpoints.js';
import { items, SCENARIO_LABELS } from './ui.jsx';
import { useT } from '../i18n/index.js';

// Shows the active "plan ahead" context and its one-button prepared message.
export default function ContextBanner() {
  const t = useT();
  const { context, sessionId } = useStore();
  const [msg, setMsg] = useState(null);
  useEffect(() => {
    setMsg(null);
    if (!context?.context_id) return;
    API.contexts.prepared(context.context_id).then((d) => setMsg(items(d)[0] || null)).catch(() => {});
  }, [context?.context_id]);
  if (!context) return null;
  const speak = () => API.speak.say({ text: msg.text, language: msg.language, source: 'prepared', session_id: sessionId })
    .catch((e) => toast({ kind: 'error', text: e.message }));
  return (
    <div className="banner">
      <div style={{ marginRight: 'auto' }}>
        <b>{SCENARIO_LABELS[context.scenario] || context.scenario}</b>
        <br /><small>{context.purpose}</small>
      </div>
      {msg && <button className="btn hand" onClick={speak}>{t('ctx.speakPrepared')}</button>}
    </div>
  );
}
