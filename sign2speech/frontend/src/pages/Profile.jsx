import { useState } from 'react';
import * as API from '../api/endpoints.js';
import { toast } from '../state/store.js';
import { useT } from '../i18n/index.js';
import { Async, Chip, Field, items, PageHead, SCENARIO_LABELS, SensBadge, useLoad } from '../components/ui.jsx';

export default function Profile() {
  const t = useT();
  const st = useLoad(() => API.facts.list());
  const [nf, setNf] = useState({ label: '', value: '', sensitivity: 'L1' });
  const fail = (e) => toast({ kind: 'error', text: e.message });
  const run = (p) => p.then(st.reload).catch(fail);
  const toggle = (f, sc) => run(API.facts.update(f.fact_id, {
    allowed_scenarios: f.allowed_scenarios.includes(sc) ? f.allowed_scenarios.filter((x) => x !== sc) : [...f.allowed_scenarios, sc],
  }));
  const add = (e) => {
    e.preventDefault();
    if (!nf.label || !nf.value) return;
    run(API.facts.add({ ...nf, allowed_scenarios: [] })).then(() => setNf({ label: '', value: '', sensitivity: 'L1' }));
  };
  return (
    <div className="stack">
      <PageHead title={t('profile.title')} sub="Exact facts are copied, never written by AI. Secret items (PIN, OTP) are never stored." />
      <Async state={st} t={t} emptyWhen={(d) => !items(d).length}>
        {(d) => (
          <div className="grid">
            {items(d).map((f) => (
              <article key={f.fact_id} className="card stack">
                <div className="row between"><b>{f.label}</b><SensBadge level={f.sensitivity} /></div>
                <div style={{ fontSize: '1.2rem' }}>{f.value}</div>
                <div className="small muted">{t('profile.allowedIn')}</div>
                <div className="row">
                  {Object.entries(SCENARIO_LABELS).map(([sc, label]) => (
                    <Chip key={sc} on={f.allowed_scenarios.includes(sc)} onClick={() => toggle(f, sc)}>{label}</Chip>
                  ))}
                </div>
                <div className="row">
                  {f.review_due && <button className="btn hand sm" onClick={() => run(API.facts.confirm(f.fact_id))}>⏳ {t('profile.stillTrue')}</button>}
                  <button className="btn ghost sm" onClick={() => run(API.facts.remove(f.fact_id))}>{t('common.remove')}</button>
                </div>
              </article>
            ))}
          </div>
        )}
      </Async>
      <form className="card stack" onSubmit={add} style={{ maxWidth: 520 }}>
        <h3>{t('profile.add')}</h3>
        <Field label={t('profile.label')}><input value={nf.label} onChange={(e) => setNf({ ...nf, label: e.target.value })} /></Field>
        <Field label={t('profile.value')}><input value={nf.value} onChange={(e) => setNf({ ...nf, value: e.target.value })} /></Field>
        <Field label="Sensitivity">
          <select value={nf.sensitivity} onChange={(e) => setNf({ ...nf, sensitivity: e.target.value })}>
            <option value="L0">L0 · public</option><option value="L1">L1 · personal</option><option value="L2">L2 · sensitive (tap to speak)</option>
          </select>
        </Field>
        <button className="btn hand" type="submit">{t('profile.add')}</button>
      </form>
    </div>
  );
}
