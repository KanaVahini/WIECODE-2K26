// Offline stand-in for the backend (VITE_USE_MOCKS=1). Shapes follow shared/openapi.yaml.
// The real backend replaces this endpoint by endpoint; delete the file when everything is live.
import { dispatch, getState } from '../../state/store.js';

const wait = (ms = 140) => new Promise((r) => setTimeout(r, ms));
let n = 100;
const nid = (p) => `${p}_${++n}`;
const ALL = ['hospital_opd', 'pharmacy', 'bank', 'police', 'transport', 'shop'];

const db = {
  facts: [
    { fact_id: 'fct_1', label: 'Name', value: 'Ravi Kumar', sensitivity: 'L0', allowed_scenarios: ALL, source: 'user', review_due: false },
    { fact_id: 'fct_2', label: 'Allergy', value: 'Penicillin', sensitivity: 'L2', allowed_scenarios: ['hospital_opd', 'pharmacy', 'police'], source: 'user', review_due: false },
    { fact_id: 'fct_3', label: 'Medicine', value: 'Metformin 500 mg', sensitivity: 'L2', allowed_scenarios: ['hospital_opd', 'pharmacy'], source: 'user', review_due: true },
    { fact_id: 'fct_4', label: 'Blood group', value: 'B+', sensitivity: 'L1', allowed_scenarios: ['hospital_opd', 'police'], source: 'user', review_due: false },
    { fact_id: 'fct_5', label: 'Bank account', value: 'ending 4821', sensitivity: 'L2', allowed_scenarios: ['bank'], source: 'user', review_due: false },
  ],
  contacts: [
    { contact_id: 'con_1', name: 'Amma', relation: 'Mother', phone: '98xxxxxx01', honorific: 'amma', closeness: 'family', emergency_order: 1 },
    { contact_id: 'con_2', name: 'Dr. Rao', relation: 'Doctor', phone: '80xxxxxx22', honorific: 'doctor', closeness: 'official', emergency_order: null },
  ],
  persona: { language_mix: 'kn-en', register: 'polite', length: 'short', tone: 'calm', humour: false, tts_voice: 'kn_female_1' },
  contexts: [
    { context_id: 'ctx_1', scenario: 'hospital_opd', purpose: 'Fever for 3 days', place: 'City Hospital, Tumkur', when: '2026-11-27T10:30:00+05:30', partner_role: 'doctor', status: 'active', allowed_fact_ids: ['fct_2', 'fct_3'] },
    { context_id: 'ctx_2', scenario: 'bank', purpose: 'Update passbook', place: 'SBI, Sira Gate', when: '2026-11-30T11:00:00+05:30', partner_role: 'teller', status: 'upcoming', allowed_fact_ids: ['fct_5'] },
    { context_id: 'ctx_3', scenario: 'police', purpose: 'Lost phone complaint', place: 'Tumkur Town PS', when: '2026-11-12T16:00:00+05:30', partner_role: 'officer', status: 'past', allowed_fact_ids: [] },
  ],
  prepared: {
    ctx_1: [{ pm_id: 'pm_1', language: 'en', text: 'I cannot speak. I have had fever for three days. I am allergic to penicillin.' }],
    ctx_2: [{ pm_id: 'pm_2', language: 'en', text: 'I cannot speak. I would like my passbook updated, please.' }],
  },
  learned: [
    { learned_id: 'lrn_1', kind: 'new_fact', proposal: { text: 'Add Amlodipine 5 mg to your medicines?' }, created_at: '2026-11-26T18:10:00+05:30' },
    { learned_id: 'lrn_2', kind: 'new_pair', proposal: { text: 'Remember "Fever since Tuesday" as a reply to "Since when?"' }, created_at: '2026-11-26T18:12:00+05:30' },
  ],
  history: [
    { turn_id: 'trn_a', question: 'Any allergies?', action: 'accept', final_text: 'Yes, I am allergic to penicillin.', scenario: 'hospital_opd', at: '2026-11-26T10:41:00+05:30' },
    { turn_id: 'trn_b', question: 'Since when?', action: 'edit', final_text: 'Since Tuesday, doctor.', scenario: 'hospital_opd', at: '2026-11-26T10:42:00+05:30' },
    { turn_id: 'trn_c', question: 'Account number?', action: 'ignore', final_text: 'Signed: ending 4821', scenario: 'bank', at: '2026-11-20T11:05:00+05:30' },
  ],
};
const SCEN = [
  ['hospital_opd', 'Hospital OPD'], ['pharmacy', 'Pharmacy'], ['bank', 'Bank counter'],
  ['police', 'Police station'], ['transport', 'Bus / train'], ['shop', 'Shop'],
].map(([id, label]) => ({ id, label }));

const sug = (rank, text, level = 'L1', extra = {}) => ({
  suggestion_id: nid('sug'), rank, text, language: 'en', sensitivity: level, needs_confirm: level === 'L2', ...extra,
});

function answersFor(text) {
  const t = text.toLowerCase();
  const scenario = getState().context?.scenario || 'hospital_opd';
  if (/allerg/.test(t)) {
    if (scenario === 'bank') return [sug(1, 'I will sign my answer for you.', 'L0')];
    return [sug(1, 'Yes, I am allergic to penicillin.', 'L2', { source: 'profile' }), sug(2, 'Yes, penicillin. It gives me a rash.', 'L2', { source: 'history' }), sug(3, 'Allergy: penicillin only.', 'L2', { explore: true })];
  }
  if (/name/.test(t)) return [sug(1, 'My name is Ravi Kumar.', 'L0'), sug(2, 'Ravi Kumar, sir.', 'L0'), sug(3, 'I am Ravi.', 'L0', { explore: true })];
  if (/account|passbook/.test(t)) return [sug(1, 'I would like my passbook updated, please.', 'L1'), sug(2, 'My account ends with 4821.', 'L2'), sug(3, 'I will show my passbook.', 'L1', { explore: true })];
  if (/since|when/.test(t)) return [sug(1, 'Since three days, doctor.', 'L1'), sug(2, 'Since Tuesday.', 'L1'), sug(3, 'About three days now.', 'L1', { explore: true })];
  return [sug(1, 'Please give me a moment, I will sign.', 'L0'), sug(2, 'Could you repeat that, please?', 'L0'), sug(3, 'Yes.', 'L0', { explore: true })];
}

function ask(text) {
  const turn_id = nid('trn');
  dispatch('partner.transcript', { turn_id, text, language: 'en', hypotheses: [{ text, confidence: 0.94 }, { text: text.replace(/s\b/, ''), confidence: 0.41 }] });
  setTimeout(() => dispatch('suggestions.ready', { turn_id, context_id: getState().context?.context_id ?? null, items: answersFor(text), sign_myself: true, latency_ms: 1180 }), 650);
  return { turn_id };
}

let signTimers = [];
function startSign() {
  signTimers.forEach(clearTimeout);
  const seq = [['H', 'H'], ['E', 'HE'], ['L', 'HEL'], ['P', 'HELP']];
  signTimers = seq.map(([l, w], i) => setTimeout(() => {
    dispatch('sign.letter', { letter: l, confidence: 0.82 + i * 0.03 });
    dispatch('sign.word', { word: w, suggestions: w === 'HELP' ? ['HELP', 'HELLO'] : ['HELLO', 'HELP'] });
    if (w === 'HELP') dispatch('sign.sentence', { text: 'I need HELP' });
  }, 900 * (i + 1)));
}

const routes = [
  ['GET', /^\/profile$/, () => ({ name: 'Ravi Kumar', preferred_name: 'Ravi', language: 'kn-en' })],
  ['PUT', /^\/profile$/, (_, b) => b],
  ['GET', /^\/facts\/review-due$/, () => ({ items: db.facts.filter((f) => f.review_due) })],
  ['GET', /^\/facts$/, () => ({ items: db.facts })],
  ['POST', /^\/facts$/, (_, b) => { const f = { fact_id: nid('fct'), source: 'user', allowed_scenarios: [], review_due: false, ...b }; db.facts.push(f); return f; }],
  ['POST', /^\/facts\/([^/]+)\/confirm$/, ([id]) => { const f = db.facts.find((x) => x.fact_id === id); if (f) f.review_due = false; return f; }],
  ['PATCH', /^\/facts\/([^/]+)$/, ([id], b) => Object.assign(db.facts.find((x) => x.fact_id === id) || {}, b)],
  ['DELETE', /^\/facts\/([^/]+)$/, ([id]) => { db.facts = db.facts.filter((x) => x.fact_id !== id); return { deleted: true }; }],
  ['GET', /^\/contacts$/, () => ({ items: db.contacts })],
  ['POST', /^\/contacts$/, (_, b) => { const c = { contact_id: nid('con'), ...b }; db.contacts.push(c); return c; }],
  ['DELETE', /^\/contacts\/([^/]+)$/, ([id]) => { db.contacts = db.contacts.filter((x) => x.contact_id !== id); return { deleted: true }; }],
  ['GET', /^\/persona$/, () => db.persona],
  ['PUT', /^\/persona$/, (_, b) => Object.assign(db.persona, b)],
  ['POST', /^\/persona\/samples$/, (_, b) => b],
  ['GET', /^\/consent$/, () => ({ medical: true, financial: false, history: true, learning: true })],
  ['PUT', /^\/consent$/, (_, b) => b],
  ['GET', /^\/data\/export$/, () => ({ facts: db.facts, contacts: db.contacts, persona: db.persona, history: db.history })],
  ['DELETE', /^\/data$/, () => ({ deleted: true })],
  ['GET', /^\/scenarios$/, () => ({ items: SCEN })],
  ['GET', /^\/contexts\/active$/, () => db.contexts.find((c) => c.status === 'active') || null],
  ['GET', /^\/contexts\/([^/]+)\/prepared-messages$/, ([id]) => ({ items: db.prepared[id] || [] })],
  ['POST', /^\/contexts\/([^/]+)\/prepared-messages\/generate$/, ([id]) => {
    const c = db.contexts.find((x) => x.context_id === id);
    db.prepared[id] = [{ pm_id: nid('pm'), language: 'en', text: `I cannot speak. I am here for: ${c?.purpose || 'my visit'}. Please be patient with me.` }];
    return { items: db.prepared[id] };
  }],
  ['PUT', /^\/contexts\/([^/]+)\/prepared-messages$/, ([id], b) => { db.prepared[id] = b.items; return { items: b.items }; }],
  ['POST', /^\/contexts\/([^/]+)\/activate$/, ([id]) => {
    db.contexts.forEach((c) => { if (c.status === 'active') c.status = 'past'; });
    const c = db.contexts.find((x) => x.context_id === id); c.status = 'active';
    dispatch('context.activated', { context_id: id, scenario: c.scenario, purpose: c.purpose });
    return c;
  }],
  ['POST', /^\/contexts\/([^/]+)\/end$/, ([id]) => { const c = db.contexts.find((x) => x.context_id === id); if (c) c.status = 'past'; dispatch('context.ended', { context_id: id }); return c; }],
  ['GET', /^\/contexts$/, () => ({ items: db.contexts })],
  ['POST', /^\/contexts$/, (_, b) => { const c = { context_id: nid('ctx'), status: 'upcoming', allowed_fact_ids: [], ...b }; db.contexts.push(c); return c; }],
  ['GET', /^\/contexts\/([^/]+)$/, ([id]) => db.contexts.find((c) => c.context_id === id)],
  ['PATCH', /^\/contexts\/([^/]+)$/, ([id], b) => Object.assign(db.contexts.find((c) => c.context_id === id) || {}, b)],
  ['POST', /^\/sessions$/, () => ({ session_id: nid('ses') })],
  ['POST', /^\/sessions\/([^/]+)\/end$/, () => ({ ended: true })],
  ['GET', /^\/sessions\/([^/]+)\/state$/, () => ({
    scenario: getState().context?.scenario || 'hospital_opd', purpose: getState().context?.purpose || 'fever 3 days', partner_role: 'doctor', language: 'kn-en', closeness: 'official',
    turns: getState().transcript ? [{ who: 'partner', text: getState().transcript.text }] : [], filled_slots: { complaint: 'fever, 3 days' }, open_slots: ['onset', 'allergy', 'medicines'], pending: null, urgency: 'normal',
  })],
  ['POST', /^\/sessions\/([^/]+)\/questions$/, (_, b) => ask(b.text)],
  ['POST', /^\/turns\/([^/]+)\/choice$/, ([id], b) => {
    if (b.action === 'accept' || b.action === 'edit') {
      const text = b.final_text || getState().suggestions.find((s) => s.suggestion_id === b.suggestion_id)?.text || '';
      setTimeout(() => dispatch('speech.playing', { audio_url: 'mock:tts', text, source: b.action === 'edit' ? 'edited' : 'suggestion' }), 300);
      if (b.action === 'edit') setTimeout(() => dispatch('learned.proposed', { learned_id: nid('lrn'), kind: 'new_pair', proposal: { text: `Remember “${text}” for next time?` } }), 1400);
    }
    return { turn_id: id, action: b.action };
  }],
  ['GET', /^\/turns\/([^/]+)$/, ([id]) => ({ turn_id: id })],
  ['POST', /^\/speak$/, (_, b) => { setTimeout(() => dispatch('speech.playing', { audio_url: 'mock:tts', text: b.text, source: b.source }), 200); return { audio_url: 'mock:tts' }; }],
  ['GET', /^\/speak\/voices$/, () => ({ items: [{ id: 'kn_female_1', label: 'Kannada · female' }, { id: 'hi_male_1', label: 'Hindi · male' }, { id: 'en_female_1', label: 'English · female' }] })],
  ['GET', /^\/device\/status$/, () => getState().device],
  ['POST', /^\/device\/control$/, (_, b) => { dispatch('device.status', b); return { ...getState().device }; }],
  ['POST', /^\/device\/config$/, (_, b) => b],
  ['GET', /^\/sign\/status$/, () => ({ running: false })],
  ['POST', /^\/sign\/start$/, () => { startSign(); return { running: true }; }],
  ['POST', /^\/sign\/stop$/, () => { signTimers.forEach(clearTimeout); return { running: false }; }],
  ['POST', /^\/sign\/clear$/, () => { dispatch('sign.sentence', { text: '' }); dispatch('sign.word', { word: '', suggestions: [] }); return { ok: true }; }],
  ['POST', /^\/sign\/commit$/, (_, b) => { setTimeout(() => dispatch('speech.playing', { audio_url: 'mock:tts', text: b.text, source: 'signed' }), 200); return { audio_url: 'mock:tts' }; }],
  ['GET', /^\/sign\/shortcuts$/, () => ({ items: [{ trigger: 'HP', expands_to: 'I need help, please.' }] })],
  ['GET', /^\/history\/stats$/, () => ({ accept_rate: 0.62, edit_rate: 0.14, signs_saved: 37, top3_hit: 0.84 })],
  ['GET', /^\/history$/, () => ({ items: db.history })],
  ['GET', /^\/learned$/, () => ({ items: db.learned })],
  ['POST', /^\/learned\/([^/]+)\/(approve|reject)$/, ([id]) => { db.learned = db.learned.filter((l) => l.learned_id !== id); return { ok: true }; }],
  ['GET', /^\/phrases$/, () => ({ items: [] })],
  ['POST', /^\/emergency\/trigger$/, () => {
    const text = 'I cannot speak. Please call my emergency contact: Amma, 98xxxxxx01.';
    dispatch('emergency.triggered', { text, contacts: db.contacts.filter((c) => c.emergency_order) });
    setTimeout(() => dispatch('speech.playing', { audio_url: 'mock:tts', text, source: 'emergency' }), 200);
    return { text };
  }],
  ['GET', /^\/debug\/turn\/([^/]+)$/, () => ({
    context_state: { scenario: getState().context?.scenario || 'hospital_opd', partner_role: 'doctor', open_slots: ['allergy', 'medicines'], urgency: 'normal' },
    rewritten: 'Is the patient allergic to any medicine?', act: 'ask_info', slot: 'allergy',
    evidence: [{ id: 'f_0231', kind: 'kg', text: 'ALLERGIC_TO Penicillin (L2, current)' }, { id: 'qa_14', kind: 'vector', text: '“Yes, penicillin” accepted 4×' }],
    dropped: [{ text: 'My account ends with 4821.', reason: 'policy: L2 financial not allowed in hospital_opd' }, { text: 'No known allergies.', reason: 'grounding: contradicts profile' }],
    stages: [{ name: 'rewrite', ms: 210 }, { name: 'classify', ms: 180 }, { name: 'retrieve', ms: 240 }, { name: 'ground + gate', ms: 90 }, { name: 'rank', ms: 60 }],
    latency_ms: 780,
  })],
  ['GET', /^\/health$/, () => ({ status: 'mock' })],
];

export async function mockRequest(method, path, body) {
  await wait();
  const clean = path.split('?')[0];
  for (const [m, re, fn] of routes) {
    const hit = m === method && clean.match(re);
    if (hit) return JSON.parse(JSON.stringify(fn(hit.slice(1), body) ?? null));
  }
  throw new Error(`mock: no route for ${method} ${path}`);
}

export function startMockWs() {
  dispatch('device.status', { online: true, camera_on: true, mic_on: true, rssi: -58, stream_url: 'http://192.168.1.50:81/stream' });
  const hb = setInterval(() => dispatch('device.status', { rssi: -55 - Math.round(Math.random() * 14) }), 5000);
  return () => { clearInterval(hb); signTimers.forEach(clearTimeout); };
}
