import { useEffect, useState } from 'react';
import * as API from '../api/endpoints.js';
import { toast } from '../state/store.js';
import { useT } from '../i18n/index.js';
import DeviceStatus from '../components/DeviceStatus.jsx';
import EnableSound from '../components/EnableSound.jsx';
import { Field, items, PageHead, Switch, useLoad } from '../components/ui.jsx';

const LABELS = { medical: 'Use my medical facts', financial: 'Use my masked bank / ID facts', history: 'Remember my past replies', learning: 'Suggest new facts from what I say' };

export default function Settings() {
  const t = useT();
  const voices = useLoad(() => API.speak.voices());
  const [c, setC] = useState(null);
  const [ip, setIp] = useState('');
  const [voice, setVoice] = useState('');
  const fail = (e) => toast({ kind: 'error', text: e.message });
  useEffect(() => { API.consent.get().then(setC).catch(fail); }, []);

  const setConsent = (k, v) => { const n = { ...c, [k]: v }; setC(n); API.consent.save(n).catch(fail); };
  const exportData = async () => {
    try {
      const data = await API.consent.exportData();
      const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })), download: 'sign2speech-export.json' });
      a.click(); URL.revokeObjectURL(a.href);
    } catch (e) { fail(e); }
  };
  const wipe = () => window.confirm('Delete ALL your data from this device? This cannot be undone.')
    && API.consent.deleteAll().then(() => toast({ kind: 'ok', text: 'All data deleted' })).catch(fail);

  return (
    <div className="stack" style={{ maxWidth: 640 }}>
      <PageHead title={t('settings.title')} />
      <section className="card stack">
        <h2>{t('settings.device')}</h2>
        <DeviceStatus />
        <Field label={t('settings.espIp')}>
          <div className="row">
            <input style={{ flex: 1, minHeight: 48, padding: '8px 14px', borderRadius: 8, border: '2px solid var(--line)', background: 'var(--bg)' }} value={ip} placeholder="192.168.1.50" onChange={(e) => setIp(e.target.value)} />
            <button className="btn sm" onClick={() => API.device.config({ esp_ip: ip }).then(() => toast({ kind: 'ok', text: 'Saved' })).catch(fail)}>{t('common.save')}</button>
          </div>
        </Field>
      </section>
      <section className="card stack">
        <h2>{t('settings.voice')}</h2>
        <Field label={t('settings.voice')}>
          <select value={voice} onChange={(e) => setVoice(e.target.value)}>
            <option value="">—</option>{items(voices.data).map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
          </select>
        </Field>
        <EnableSound />
      </section>
      <section className="card stack">
        <h2>{t('settings.privacy')}</h2>
        {c && Object.entries(LABELS).map(([k, label]) => <Switch key={k} label={label} checked={c[k]} onChange={(v) => setConsent(k, v)} />)}
        <div className="row">
          <button className="btn" onClick={exportData}>⬇ {t('settings.export')}</button>
          <button className="btn danger" onClick={wipe}>{t('settings.delete')}</button>
        </div>
      </section>
    </div>
  );
}
