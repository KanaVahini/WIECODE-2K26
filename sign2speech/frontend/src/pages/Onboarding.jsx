import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import * as API from '../api/endpoints.js';
import { toast } from '../state/store.js';
import { useT } from '../i18n/index.js';
import { PageHead, TextField, Switch } from '../components/ui.jsx';

const STEPS = [
  { title: 'Who are you?', fields: [['name', 'Full name'], ['preferred_name', 'Name people call you'], ['dob', 'Date of birth', 'date'], ['phone', 'Phone', 'tel']] },
  { title: 'Home & health', fields: [['address', 'Home area'], ['blood_group', 'Blood group'], ['allergies', 'Allergies (comma separated)'], ['medicines', 'Current medicines + dose']] },
  { title: 'Emergency contact', fields: [['ec_name', 'Name'], ['ec_relation', 'Relation'], ['ec_phone', 'Phone', 'tel']] },
  { title: 'How do you like to sound?', style: true },
  { title: 'Your consent', consent: true },
];
const STYLES = [
  ['short', 'Short & direct', '“Penicillin allergy.”'],
  ['polite', 'Polite & full', '“Yes doctor, I am allergic to penicillin, thank you.”'],
  ['mixed', 'Friendly, Kannada + English', '“Yes doctor, penicillin allergy ide.”'],
];

export default function Onboarding() {
  const t = useT();
  const nav = useNavigate();
  const [i, setI] = useState(0);
  const [f, setF] = useState({ style: 'polite', consent: { medical: true, financial: false, history: true, learning: true } });
  const step = STEPS[i];
  const set = (k) => (v) => setF((x) => ({ ...x, [k]: v }));

  const finish = async () => {
    try {
      await API.profile.save({ name: f.name, preferred_name: f.preferred_name, dob: f.dob, phone: f.phone });
      const fact = (label, value, sensitivity, scen) => value && API.facts.add({ label, value, sensitivity, allowed_scenarios: scen });
      await Promise.all([
        fact('Address', f.address, 'L1', ['hospital_opd', 'bank', 'police']),
        fact('Blood group', f.blood_group, 'L1', ['hospital_opd', 'police']),
        fact('Allergy', f.allergies, 'L2', ['hospital_opd', 'pharmacy', 'police']),
        fact('Medicine', f.medicines, 'L2', ['hospital_opd', 'pharmacy']),
        f.ec_name && API.contacts.add({ name: f.ec_name, relation: f.ec_relation, phone: f.ec_phone, emergency_order: 1 }),
        API.persona.samples({ style: f.style }),
        API.consent.save(f.consent),
      ]);
      nav('/');
    } catch (e) { toast({ kind: 'error', text: e.message }); }
  };

  return (
    <div className="stack" style={{ maxWidth: 640 }}>
      <PageHead title={t('onb.title')} sub={`${i + 1} / ${STEPS.length} · 5 min`} />
      <div className="steps">{STEPS.map((_, n) => <i key={n} className={n <= i ? 'on' : ''} />)}</div>
      <div className="card stack">
        <h2>{step.title}</h2>
        {step.fields?.map(([k, label, type]) => <TextField key={k} label={label} type={type} value={f[k]} onChange={set(k)} />)}
        {step.style && STYLES.map(([id, name, ex]) => (
          <button key={id} className={'choice' + (f.style === id ? ' on' : '')} onClick={() => set('style')(id)}>
            <b>{name}</b><br /><span className="small">{ex}</span>
          </button>
        ))}
        {step.consent && (
          <>
            <p className="muted small">Stored on your device. You can export or delete everything in Settings.</p>
            {[['medical', 'Use my medical facts'], ['financial', 'Use my masked bank / ID facts'], ['history', 'Remember my past replies'], ['learning', 'Suggest new facts from what I say']].map(([k, label]) => (
              <Switch key={k} label={label} checked={f.consent[k]} onChange={(v) => set('consent')({ ...f.consent, [k]: v })} />
            ))}
          </>
        )}
      </div>
      <div className="row between">
        <button className="btn ghost" disabled={i === 0} onClick={() => setI(i - 1)}>{t('onb.back')}</button>
        {i < STEPS.length - 1
          ? <button className="btn hand" onClick={() => setI(i + 1)}>{t('onb.next')}</button>
          : <button className="btn hand" onClick={finish}>{t('onb.finish')}</button>}
      </div>
    </div>
  );
}
