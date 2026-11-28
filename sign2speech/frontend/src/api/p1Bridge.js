import { dispatch, getState } from '../state/store.js';

const BASE = 'http://127.0.0.1:8001';
const USER_ID = 'usr_demo_001';

const ROLES = {
  hospital_opd: 'doctor',
  pharmacy: 'pharmacist',
  bank: 'bank_staff',
  police: 'police_officer',
  transport: 'ticket_staff',
  shop: 'shopkeeper',
};

export async function p1Request(method, path, body) {
  const response = await fetch(`${BASE}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
    },
    ...(body !== undefined
      ? { body: JSON.stringify(body) }
      : {}),
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : JSON.stringify(data.detail || data)
    );
  }

  return data;
}

export async function predictRealReply(sessionId, body) {
  const state = getState();

  const scenario =
    state.context?.scenario || 'hospital_opd';

  const language = body.language || 'en';

  const result = await p1Request(
    'POST',
    '/replies/predict',
    {
      user_id: USER_ID,
      question: body.text,
      scenario,
      partner_role: ROLES[scenario],
      language,
      session_id: sessionId,
      turns: [],
    }
  );

  dispatch('partner.transcript', {
    turn_id: result.turn_id,
    text: body.text,
    language,
    hypotheses: [],
  });

  dispatch('suggestions.ready', {
    turn_id: result.turn_id,
    context_id: null,
    items: result.suggestions.map((item, index) => ({
      ...item,
      suggestion_id: item.id,
      rank: index + 1,
      needs_confirm: true,
    })),
    sign_myself: result.can_sign,
    latency_ms: result.latency_ms,
  });

  return {
    turn_id: result.turn_id,
    feedback_available: result.feedback_available,
  };
}