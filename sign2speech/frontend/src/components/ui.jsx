import { useCallback, useEffect, useState } from 'react';

// Small shared bits used by every page.
export function useLoad(fn, deps = []) {
  const [st, setSt] = useState({ data: null, loading: true, error: null });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(() => {
    setSt((s) => ({ ...s, loading: true }));
    fn().then((data) => setSt({ data, loading: false, error: null }))
      .catch((error) => setSt({ data: null, loading: false, error }));
  }, deps);
  useEffect(run, [run]);
  return { ...st, reload: run };
}
export const items = (d) => (Array.isArray(d) ? d : d?.items || []);

export const Chip = ({ on, onClick, children }) => (
  <button type="button" className={'chip' + (on ? ' on' : '')} aria-pressed={!!on} onClick={onClick}>{children}</button>
);
export const Switch = ({ checked, onChange, label }) => (
  <label className="switch">
    <input type="checkbox" checked={!!checked} onChange={(e) => onChange(e.target.checked)} />
    <span />{label}
  </label>
);
export const Field = ({ label, children }) => <label className="field"><span>{label}</span>{children}</label>;
export const TextField = ({ label, value, onChange, ...rest }) => (
  <Field label={label}><input value={value ?? ''} onChange={(e) => onChange(e.target.value)} {...rest} /></Field>
);
export const SensBadge = ({ level }) => (
  <span className={'badge ' + (level === 'L2' ? 'l2' : level === 'L3' ? 'l3' : '')}>
    {level === 'L2' || level === 'L3' ? '🔒' : ''} {level}
  </span>
);
export const PageHead = ({ title, sub, children }) => (
  <div className="pagehead row between">
    <div><h1>{title}</h1>{sub && <p>{sub}</p>}</div>
    <div className="row">{children}</div>
  </div>
);
export function Async({ state, t, children, emptyWhen }) {
  if (state.loading && !state.data) return <p className="muted">{t('common.loading')}</p>;
  if (state.error) return <p className="err">{state.error.message}</p>;
  if (emptyWhen && emptyWhen(state.data)) return <div className="empty">{t('common.empty')}</div>;
  return children(state.data);
}
export const SCENARIO_LABELS = {
  hospital_opd: 'Hospital OPD', pharmacy: 'Pharmacy', bank: 'Bank counter',
  police: 'Police station', transport: 'Bus / train', shop: 'Shop',
};
