import { useEffect, useRef, useState } from 'react';
import { useT } from '../i18n/index.js';

export default function EditReplyDialog({ initial, onSave, onCancel }) {
  const t = useT();
  const [text, setText] = useState(initial);
  const ref = useRef(null);
  useEffect(() => { ref.current?.focus(); }, []);
  return (
    <div className="overlay" role="dialog" aria-modal="true" onKeyDown={(e) => e.key === 'Escape' && onCancel()}>
      <div className="dialog stack">
        <h2>{t('card.edit')}</h2>
        <textarea ref={ref} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="row">
          <button className="btn hand" disabled={!text.trim()} onClick={() => onSave(text.trim())}>{t('card.accept')}</button>
          <button className="btn ghost" onClick={onCancel}>{t('common.cancel')}</button>
        </div>
      </div>
    </div>
  );
}
