// One function per REST path from shared/openapi.yaml. Pages never call fetch directly.
import { get, post, put, patch, del } from './client.js';

const q = (o = {}) => {
  const s = new URLSearchParams(Object.entries(o).filter(([, v]) => v != null && v !== '')).toString();
  return s ? `?${s}` : '';
};

export const profile = { get: () => get('/profile'), save: (b) => put('/profile', b) };
export const facts = {
  list: (o) => get('/facts' + q(o)),
  add: (b) => post('/facts', b),
  update: (id, b) => patch(`/facts/${id}`, b),
  remove: (id) => del(`/facts/${id}`),
  confirm: (id) => post(`/facts/${id}/confirm`),
  reviewDue: () => get('/facts/review-due'),
};
export const contacts = {
  list: () => get('/contacts'),
  add: (b) => post('/contacts', b),
  update: (id, b) => patch(`/contacts/${id}`, b),
  remove: (id) => del(`/contacts/${id}`),
};
export const persona = { get: () => get('/persona'), save: (b) => put('/persona', b), samples: (b) => post('/persona/samples', b) };
export const consent = { get: () => get('/consent'), save: (b) => put('/consent', b), exportData: () => get('/data/export'), deleteAll: () => del('/data') };
export const scenarios = { list: () => get('/scenarios') };
export const contexts = {
  list: (o) => get('/contexts' + q(o)),
  get: (id) => get(`/contexts/${id}`),
  active: () => get('/contexts/active'),
  create: (b) => post('/contexts', b),
  update: (id, b) => patch(`/contexts/${id}`, b),
  activate: (id) => post(`/contexts/${id}/activate`),
  end: (id) => post(`/contexts/${id}/end`),
  prepared: (id) => get(`/contexts/${id}/prepared-messages`),
  generatePrepared: (id) => post(`/contexts/${id}/prepared-messages/generate`),
  savePrepared: (id, b) => put(`/contexts/${id}/prepared-messages`, b),
};
export const sessions = {
  create: (b) => post('/sessions', b),
  end: (id) => post(`/sessions/${id}/end`),
  state: (id) => get(`/sessions/${id}/state`),
  turns: (id) => get(`/sessions/${id}/turns`),
  question: (id, b) => post(`/sessions/${id}/questions`, b),
};
export const turns = {
  get: (id) => get(`/turns/${id}`),
  choice: (id, b) => post(`/turns/${id}/choice`, b),
};
export const speak = { say: (b) => post('/speak', b), voices: () => get('/speak/voices') };
export const device = {
  status: () => get('/device/status'),
  control: (b) => post('/device/control', b),
  config: (b) => post('/device/config', b),
};
export const sign = {
  status: () => get('/sign/status'),
  start: (b) => post('/sign/start', b),
  stop: () => post('/sign/stop'),
  clear: () => post('/sign/clear'),
  commit: (b) => post('/sign/commit', b),
  shortcuts: () => get('/sign/shortcuts'),
};
export const history = { list: (o) => get('/history' + q(o)), stats: () => get('/history/stats') };
export const learned = {
  list: () => get('/learned'),
  approve: (id) => post(`/learned/${id}/approve`),
  reject: (id) => post(`/learned/${id}/reject`),
};
export const phrases = { list: (o) => get('/phrases' + q(o)) };
export const emergency = { trigger: (b) => post('/emergency/trigger', b) };
export const debug = { turn: (id) => get(`/debug/turn/${id}`), health: () => get('/health') };
