import { useSyncExternalStore } from 'react';
import en from './en.json';
import hi from './hi.json';
import kn from './kn.json';

const packs = { en, hi, kn };
export const LANGS = [{ id: 'en', label: 'EN' }, { id: 'hi', label: 'हिं' }, { id: 'kn', label: 'ಕನ್ನಡ' }];
let lang = (() => { try { return localStorage.getItem('s2s_lang') || 'en'; } catch { return 'en'; } })();
const subs = new Set();
export const setLang = (l) => {
  lang = l;
  try { localStorage.setItem('s2s_lang', l); } catch { /* private mode */ }
  document.documentElement.lang = l;
  subs.forEach((f) => f());
};
export function useT() {
  const l = useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => lang);
  const t = (k, v) => {
    let s = packs[l][k] ?? en[k] ?? k;
    if (v) for (const x in v) s = s.replace(`{${x}}`, v[x]);
    return s;
  };
  t.lang = l;
  return t;
}
