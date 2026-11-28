import { useSyncExternalStore } from 'react';

// Live session store. ws.js calls dispatch(eventName, data); pages read with useStore().
let state = {
  sessionId: null,
  connected: false,
  device: { online: false, camera_on: false, mic_on: false, rssi: null, stream_url: null },
  turnId: null,
  transcript: null,      // {turn_id,text,language,hypotheses[]}
  suggestions: [],       // Suggestion[]
  signMyself: false,
  latencyMs: null,
  chosen: null,          // {action, id}
  sign: { letter: null, confidence: 0, word: '', suggestions: [], text: '' },
  context: null,         // {context_id,scenario,purpose}
  audio: null,           // {audio_url,text,source,at}
  emergency: null,
  toasts: [],
  soundOn: false,
};
const subs = new Set();
const subscribe = (f) => { subs.add(f); return () => subs.delete(f); };
export const getState = () => state;
export const setState = (p) => {
  state = { ...state, ...(typeof p === 'function' ? p(state) : p) };
  subs.forEach((f) => f());
};
export const useStore = () => useSyncExternalStore(subscribe, getState);

let tid = 0;
export const dismiss = (id) => setState((s) => ({ toasts: s.toasts.filter((x) => x.id !== id) }));
export function toast(t) {
  const id = ++tid;
  setState((s) => ({ toasts: [...s.toasts, { id, kind: 'info', ...t }] }));
  if (!t.sticky) setTimeout(() => dismiss(id), 6000);
  return id;
}

// Bus topic == WebSocket event name (see ws_events.md)
export function dispatch(event, data = {}) {
  switch (event) {
    case 'device.status':
      return setState((s) => ({ device: { ...s.device, ...data } }));
    case 'device.button':
      return setState((s) => (data.button === 'camera' || data.button === 'mic'
        ? { device: { ...s.device, [`${data.button}_on`]: !!data.state } } : {}));
    case 'partner.transcript':
      return setState({ transcript: data, turnId: data.turn_id, suggestions: [], chosen: null, signMyself: false });
    case 'suggestions.ready':
      return setState({ turnId: data.turn_id, suggestions: data.items || [], signMyself: !!data.sign_myself, latencyMs: data.latency_ms ?? null, chosen: null });
    case 'speech.playing':
      return setState({ audio: { ...data, at: Date.now() } });
    case 'sign.letter':
      return setState((s) => ({ sign: { ...s.sign, letter: data.letter, confidence: data.confidence ?? 0 } }));
    case 'sign.word':
      return setState((s) => ({ sign: { ...s.sign, word: data.word, suggestions: data.suggestions || [] } }));
    case 'sign.sentence':
      return setState((s) => ({ sign: { ...s.sign, text: data.text } }));
    case 'context.activated':
      toast({ kind: 'ok', text: `Context on: ${data.purpose || data.scenario}` });
      return setState({ context: data });
    case 'context.ended':
      return setState({ context: null });
    case 'emergency.triggered':
      return setState({ emergency: data });
    case 'learned.proposed':
      return toast({ kind: 'learned', sticky: true, ...data });
    case 'error.notice':
      return toast({ kind: 'error', text: data.message });
    default:
  }
}
