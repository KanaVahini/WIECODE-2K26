import { mockRequest } from './mocks/index.js';
import { predictRealReply } from './p1Bridge.js';

export const API_BASE = import.meta.env.VITE_API_BASE || `http://${location.hostname}:8000`;
export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === '1';
export const P1_REAL =
  USE_MOCKS && import.meta.env.VITE_P1_REAL === '1';

export class ApiError extends Error {
  constructor(code, message, status) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

// Unwraps {ok:true,data} / {ok:false,error:{code,message}} from shared/openapi.yaml
export async function api(method, path, body) {
  if (P1_REAL && method === 'POST') {
  const questionMatch = path.match(
    /^\/sessions\/([^/]+)\/questions$/
  );

  if (questionMatch) {
    return predictRealReply(questionMatch[1], body);
  }

  if (
    /^\/turns\/[^/]+\/choice$/.test(path) ||
    path === '/speak' ||
    path.startsWith('/sign/') ||
    path.startsWith('/device/') ||
    path.startsWith('/emergency/')
  ) {
    throw new ApiError(
      'not_connected',
      'This feature is not connected in P1 test mode.',
      501
    );
  }
}

if (USE_MOCKS) return mockRequest(method, path, body);
  let res;
  try {
    res = await fetch(`${API_BASE}/api/v1${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError('network', 'Cannot reach the backend. Are the laptop and phone on the same Wi-Fi?', 0);
  }
  let json;
  try { json = await res.json(); } catch { throw new ApiError('bad_response', 'Unexpected reply from the backend', res.status); }
  if (!json.ok) throw new ApiError(json.error?.code || 'error', json.error?.message || 'Something went wrong', res.status);
  return json.data;
}

export const get = (p) => api('GET', p);
export const post = (p, b) => api('POST', p, b ?? {});
export const put = (p, b) => api('PUT', p, b);
export const patch = (p, b) => api('PATCH', p, b);
export const del = (p) => api('DELETE', p);

// audio_url from speech.playing is relative to the backend, or "mock:" in mock mode
export const audioUrl = (u = '') => (/^(https?:|mock:)/.test(u) ? u : API_BASE + u);
