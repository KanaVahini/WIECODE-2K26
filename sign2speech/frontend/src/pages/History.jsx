import * as API from '../api/endpoints.js';
import { useT } from '../i18n/index.js';
import { Async, items, PageHead, SCENARIO_LABELS, useLoad } from '../components/ui.jsx';

const pct = (x) => `${Math.round((x ?? 0) * 100)}%`;
const ICON = { accept: '✅', edit: '✏️', ignore: '🙈', not_relevant: '🚫', sign_myself: '✋' };

export default function History() {
  const t = useT();
  const stats = useLoad(() => API.history.stats());
  const list = useLoad(() => API.history.list());
  return (
    <div className="stack">
      <PageHead title={t('history.title')} sub="Every tap teaches the system. Edits and signed replies teach it the most." />
      <Async state={stats} t={t}>
        {(s) => (
          <div className="grid">
            {[['history.accept', pct(s.accept_rate)], ['history.edit', pct(s.edit_rate)], ['history.saved', s.signs_saved], ['history.top3', pct(s.top3_hit)]].map(([k, v]) => (
              <div key={k} className="card stat"><b>{v}</b><span className="muted">{t(k)}</span></div>
            ))}
          </div>
        )}
      </Async>
      <Async state={list} t={t} emptyWhen={(d) => !items(d).length}>
        {(d) => items(d).map((h) => (
          <article key={h.turn_id} className="card stack">
            <div className="row between"><span className="badge">{SCENARIO_LABELS[h.scenario] || h.scenario}</span><span className="small muted">{new Date(h.at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}</span></div>
            <div className="bubble voice" style={{ margin: 0 }}>{h.question}</div>
            <div className="bubble hand" style={{ margin: 0 }}>{ICON[h.action]} {h.final_text}</div>
          </article>
        ))}
      </Async>
    </div>
  );
}
