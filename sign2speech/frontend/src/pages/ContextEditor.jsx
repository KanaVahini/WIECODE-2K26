import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import * as API from '../api/endpoints.js';
import { toast } from '../state/store.js';
import { useT } from '../i18n/index.js';
import { Chip, Field, items, PageHead, SensBadge, TextField, useLoad } from '../components/ui.jsx';

const ROLES = ['doctor', 'pharmacist', 'teller', 'officer', 'shopkeeper', 'stranger'];

export default function ContextEditor() {
  const t = useT();
  const { id } = useParams();
  const nav = useNavigate();
  const isNew = id === 'new';
  const scen = useLoad(() => API.scenarios.list());
  const facts = useLoad(() => API.facts.list());
  const [c, setC] = useState({ scenario: 'hospital_opd', purpose: '', place: '', when: '', partner_role: 'doctor', allowed_fact_ids: [] });
  const [pm, setPm] = useState('');
  const fail = (e) => toast({ kind: 'error', text: e.message });

  useEffect(() => {
    if (isNew) return;
    API.contexts.get(id).then(setC).catch(fail);
    API.contexts.prepared(id).then((d) => setPm(items(d)[0]?.text || '')).catch(() => {});
  }, [id]);

  const set = (k) => (v) => setC((x) => ({ ...x, [k]: v }));
  const toggleFact = (fid) => set('allowed_fact_ids')(c.allowed_fact_ids.includes(fid) ? c.allowed_fact_ids.filter((x) => x !== fid) : [...c.allowed_fact_ids, fid]);
  const save = async () => {
    try {
      const saved = isNew ? await API.contexts.create(c) : await API.contexts.update(id, c);
      if (pm.trim()) await API.contexts.savePrepared(saved.context_id || id, { items: [{ language: 'en', text: pm.trim() }] });
      nav('/contexts');
    } catch (e) { fail(e); }
  };
  const draft = async () => {
    if (isNew) return toast({ text: 'Save the plan first, then draft the message.' });
    try { setPm(items(await API.contexts.generatePrepared(id))[0]?.text || ''); } catch (e) { fail(e); }
  };
  const sensitive = items(facts.data).filter((f) => f.sensitivity === 'L2');

  return (
    <div className="stack" style={{ maxWidth: 680 }}>
      <PageHead title={isNew ? t('ctx.new') : t('ctx.title')} />
      <div className="card stack">
        <Field label={t('ctx.scenario')}>
          <select value={c.scenario} onChange={(e) => set('scenario')(e.target.value)}>
            {items(scen.data).map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </Field>
        <TextField label={t('ctx.purpose')} value={c.purpose} onChange={set('purpose')} />
        <TextField label={t('ctx.place')} value={c.place} onChange={set('place')} />
        <TextField label="When" type="datetime-local" value={(c.when || '').slice(0, 16)} onChange={set('when')} />
        <Field label={t('ctx.partner')}>
          <div className="row">{ROLES.map((r) => <Chip key={r} on={c.partner_role === r} onClick={() => set('partner_role')(r)}>{r}</Chip>)}</div>
        </Field>
      </div>
      <div className="card stack">
        <h3>{t('ctx.facts')}</h3>
        {sensitive.map((f) => (
          <label key={f.fact_id} className="switch">
            <input type="checkbox" checked={c.allowed_fact_ids.includes(f.fact_id)} onChange={() => toggleFact(f.fact_id)} />
            <span /> {f.label}: {f.value} <SensBadge level={f.sensitivity} />
          </label>
        ))}
      </div>
      <div className="card stack">
        <div className="row between"><h3 style={{ margin: 0 }}>{t('ctx.prepared')}</h3><button className="btn sm" onClick={draft}>✨ {t('ctx.generate')}</button></div>
        <textarea className="field" style={{ width: '100%', minHeight: 96, padding: 12, borderRadius: 8, border: '2px solid var(--line)', background: 'var(--bg)' }} value={pm} onChange={(e) => setPm(e.target.value)} />
      </div>
      <div className="row"><button className="btn hand" onClick={save}>{t('common.save')}</button><button className="btn ghost" onClick={() => nav('/contexts')}>{t('common.cancel')}</button></div>
    </div>
  );
}
