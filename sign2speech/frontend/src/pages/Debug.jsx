import { useStore } from '../state/store.js';
import * as API from '../api/endpoints.js';
import { useT } from '../i18n/index.js';
import { Async, PageHead, useLoad } from '../components/ui.jsx';

// What judges watch: the context state, the evidence, what was dropped and why, and where the time went.
export default function Debug() {
  const t = useT();
  const { turnId, sessionId, transcript, latencyMs } = useStore();
  const st = useLoad(() => (turnId ? API.debug.turn(turnId) : Promise.resolve(null)), [turnId]);
  return (
    <div className="stack">
      <PageHead title={t('debug.title')} sub={turnId ? `${sessionId} · ${turnId}` : 'Ask a question on Live first.'} />
      {transcript && <div className="bubble voice" style={{ margin: 0 }}>{transcript.text}</div>}
      <Async state={st} t={t}>
        {(d) => d && (
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(300px,1fr))' }}>
            <section className="card stack"><h3>Context state</h3><pre className="code">{JSON.stringify(d.context_state, null, 2)}</pre>
              <p className="small muted">rewritten → “{d.rewritten}” · {d.act} · slot: {d.slot}</p></section>
            <section className="card stack"><h3>Evidence used</h3>
              {d.evidence.map((e) => <div key={e.id}><span className="badge">{e.kind}</span> {e.text}</div>)}</section>
            <section className="card stack"><h3>Dropped candidates</h3>
              {d.dropped.map((x, i) => <div key={i}><b>“{x.text}”</b><br /><span className="small err">{x.reason}</span></div>)}</section>
            <section className="card stack"><h3>Latency · {((latencyMs ?? d.latency_ms) / 1000).toFixed(1)} s</h3>
              {d.stages.map((s) => (
                <div key={s.name}><div className="row between small"><span>{s.name}</span><span>{s.ms} ms</span></div>
                  <div className="bar" style={{ width: `${Math.max(4, (s.ms / d.latency_ms) * 100)}%` }} /></div>
              ))}</section>
          </div>
        )}
      </Async>
    </div>
  );
}
