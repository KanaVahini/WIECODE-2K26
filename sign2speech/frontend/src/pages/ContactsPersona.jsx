import { useEffect, useState } from 'react';
import * as API from '../api/endpoints.js';
import { toast } from '../state/store.js';
import { useT } from '../i18n/index.js';
import { Async, Chip, Field, items, PageHead, Switch, TextField, useLoad } from '../components/ui.jsx';

const OPTS = {
  language_mix: ['kn', 'hi', 'en', 'kn-en'],
  register: ['casual', 'polite', 'formal'],
  length: ['short', 'medium', 'full'],
  tone: ['calm', 'cheerful', 'firm'],
};

export default function ContactsPersona() {
  const t = useT();
  const cs = useLoad(() => API.contacts.list());
  const voices = useLoad(() => API.speak.voices());
  const [p, setP] = useState(null);
  const [nc, setNc] = useState({ name: '', relation: '', phone: '', honorific: '', closeness: 'family' });
  const fail = (e) => toast({ kind: 'error', text: e.message });
  useEffect(() => { API.persona.get().then(setP).catch(fail); }, []);
  const savePersona = (patch) => { const n = { ...p, ...patch }; setP(n); API.persona.save(n).catch(fail); };
  const addContact = (e) => { e.preventDefault(); if (nc.name) API.contacts.add(nc).then(() => { setNc({ ...nc, name: '', relation: '', phone: '' }); cs.reload(); }).catch(fail); };

  return (
    <div className="stack">
      <PageHead title={t('people.title')} />
      <h2>{t('people.contacts')}</h2>
      <Async state={cs} t={t} emptyWhen={(d) => !items(d).length}>
        {(d) => (
          <div className="grid">
            {items(d).map((c) => (
              <article key={c.contact_id} className="card stack">
                <div className="row between"><b>{c.name}</b>{c.emergency_order && <span className="badge l2">🚨 #{c.emergency_order}</span>}</div>
                <div className="muted">{c.relation} · {c.phone}</div>
                <div className="small">calls them “{c.honorific}” · {c.closeness}</div>
                <button className="btn ghost sm" onClick={() => API.contacts.remove(c.contact_id).then(cs.reload).catch(fail)}>{t('common.remove')}</button>
              </article>
            ))}
          </div>
        )}
      </Async>
      <form className="card stack" onSubmit={addContact} style={{ maxWidth: 520 }}>
        <h3>{t('people.addContact')}</h3>
        <TextField label="Name" value={nc.name} onChange={(v) => setNc({ ...nc, name: v })} />
        <TextField label="Relation" value={nc.relation} onChange={(v) => setNc({ ...nc, relation: v })} />
        <TextField label="Phone" type="tel" value={nc.phone} onChange={(v) => setNc({ ...nc, phone: v })} />
        <TextField label="You call them (sir, madam, anna, amma…)" value={nc.honorific} onChange={(v) => setNc({ ...nc, honorific: v })} />
        <button className="btn hand" type="submit">{t('people.addContact')}</button>
      </form>

      <h2>{t('people.persona')}</h2>
      {p && (
        <div className="card stack">
          {Object.entries(OPTS).map(([k, list]) => (
            <Field key={k} label={k.replace('_', ' ')}>
              <div className="row">{list.map((o) => <Chip key={o} on={p[k] === o} onClick={() => savePersona({ [k]: o })}>{o}</Chip>)}</div>
            </Field>
          ))}
          <Switch label="Light humour & small talk" checked={p.humour} onChange={(v) => savePersona({ humour: v })} />
          <Field label={t('settings.voice')}>
            <select value={p.tts_voice} onChange={(e) => savePersona({ tts_voice: e.target.value })}>
              {items(voices.data).map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
            </select>
          </Field>
        </div>
      )}
    </div>
  );
}
