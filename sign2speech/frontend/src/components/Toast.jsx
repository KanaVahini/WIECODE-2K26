import { useStore, dismiss } from '../state/store.js';
import * as API from '../api/endpoints.js';
import { useT } from '../i18n/index.js';

export default function Toasts() {
  const t = useT();
  const { toasts } = useStore();
  const decide = async (x, approve) => {
    try { await (approve ? API.learned.approve(x.learned_id) : API.learned.reject(x.learned_id)); } catch { /* shown in Review */ }
    dismiss(x.id);
  };
  return (
    <div className="toasts" aria-live="polite">
      {toasts.map((x) => (
        <div key={x.id} className={'toast ' + x.kind} role="status">
          {x.kind === 'learned' ? (
            <>
              <div>💡 {x.proposal?.text}</div>
              <div className="row">
                <button className="btn sm hand" onClick={() => decide(x, true)}>{t('review.approve')}</button>
                <button className="btn sm ghost" style={{ color: 'inherit' }} onClick={() => decide(x, false)}>{t('review.reject')}</button>
              </div>
            </>
          ) : x.text}
        </div>
      ))}
    </div>
  );
}
