import { dispatch, setState } from '../state/store.js';
import { USE_MOCKS, API_BASE } from './client.js';
import { startMockWs } from './mocks/index.js';

// Connects /ws/dashboard?session_id=… and forwards every {event, data} envelope to the store.
// Returns a cleanup function.
export function connectDashboard(sessionId) {
  if (USE_MOCKS) {
    setState({ connected: true });
    return startMockWs();
  }
  let ws, closed = false, retry = 0, timer;
  const open = () => {
    ws = new WebSocket(`${API_BASE.replace(/^http/, 'ws')}/ws/dashboard?session_id=${sessionId}`);
    ws.onopen = () => { retry = 0; setState({ connected: true }); };
    ws.onmessage = (e) => {
      try { const m = JSON.parse(e.data); dispatch(m.event, m.data); } catch { /* ignore bad frame */ }
    };
    ws.onclose = () => {
      setState({ connected: false });
      if (!closed) timer = setTimeout(open, Math.min(1000 * 2 ** retry++, 8000));
    };
  };
  open();
  return () => { closed = true; clearTimeout(timer); ws && ws.close(); };
}
