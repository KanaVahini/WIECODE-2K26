import { Link } from 'react-router-dom';
import * as API from '../api/endpoints.js';
import { toast } from '../state/store.js';
import { useT } from '../i18n/index.js';
import { Async, items, PageHead, SCENARIO_LABELS, useLoad } from '../components/ui.jsx';

export default function Contexts() {
  const t = useT();
  const st = useLoad(() => API.contexts.list());
  const act = (fn, id) => fn(id).then(st.reload).catch((e) => toast({ kind: 'error', text: e.message }));
  return (
    <div>
      <PageHead title={t('ctx.title')} sub="Tell Sign2Speech where you are going before you get there.">
        <Link className="btn hand" to="/contexts/new">＋ {t('ctx.new')}</Link>
      </PageHead>
      <Async state={st} t={t} emptyWhen={(d) => !items(d).length}>
        {(d) => ['active', 'upcoming', 'past'].map((status) => {
          const list = items(d).filter((c) => c.status === status);
          return list.length > 0 && (
            <section key={status} style={{ marginBottom: 24 }}>
              <h2>{t('ctx.' + status)}</h2>
              <div className="grid">
                {list.map((c) => (
                  <article key={c.context_id} className="card stack">
                    <div><b>{SCENARIO_LABELS[c.scenario] || c.scenario}</b><br />{c.purpose}</div>
                    <div className="small muted">{c.place} · {new Date(c.when).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}</div>
                    <div className="row">
                      {status === 'upcoming' && <button className="btn hand sm" onClick={() => act(API.contexts.activate, c.context_id)}>{t('ctx.activate')}</button>}
                      {status === 'active' && <button className="btn sm" onClick={() => act(API.contexts.end, c.context_id)}>{t('ctx.end')}</button>}
                      <Link className="btn ghost sm" to={`/contexts/${c.context_id}`}>{t('card.edit')}</Link>
                    </div>
                  </article>
                ))}
              </div>
            </section>
          );
        })}
      </Async>
    </div>
  );
}
