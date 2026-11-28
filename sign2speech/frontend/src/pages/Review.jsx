import * as API from '../api/endpoints.js';
import { toast } from '../state/store.js';
import { useT } from '../i18n/index.js';
import { Async, items, PageHead, useLoad } from '../components/ui.jsx';

export default function Review() {
  const t = useT();
  const st = useLoad(() => API.learned.list());
  const decide = (id, ok) => (ok ? API.learned.approve(id) : API.learned.reject(id)).then(st.reload).catch((e) => toast({ kind: 'error', text: e.message }));
  return (
    <div className="stack" style={{ maxWidth: 680 }}>
      <PageHead title={t('review.title')} sub="Nothing the system guessed is used until you approve it." />
      <Async state={st} t={t} emptyWhen={(d) => !items(d).length}>
        {(d) => items(d).map((l) => (
          <article key={l.learned_id} className="card stack">
            <span className="badge">{l.kind.replace('_', ' ')}</span>
            <div style={{ fontSize: '1.15rem' }}>💡 {l.proposal?.text}</div>
            <div className="row">
              <button className="btn hand" onClick={() => decide(l.learned_id, true)}>{t('review.approve')}</button>
              <button className="btn ghost" onClick={() => decide(l.learned_id, false)}>{t('review.reject')}</button>
            </div>
          </article>
        ))}
      </Async>
    </div>
  );
}
