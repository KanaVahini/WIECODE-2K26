import { SensBadge } from './ui.jsx';
import { useT } from '../i18n/index.js';

// One predicted reply as a saffron speech bubble (the user's side). Nothing is spoken until a button is tapped.
export default function SuggestionCard({ s, dim, busy, onAccept, onEdit, onIgnore, onNotRelevant }) {
  const t = useT();
  return (
    <article className={'sug' + (s.explore ? ' explore' : '') + (dim ? ' dim' : '')}>
      <div className="meta">
        <span className="rank" aria-label={`#${s.rank}`}>{s.rank}</span>
        <span className="badge">{s.language}</span>
        {s.sensitivity && s.sensitivity !== 'L0' && <SensBadge level={s.sensitivity} />}
        {s.needs_confirm && <span className="small muted">{t('card.sensitive')}</span>}
        {s.explore && <span className="small muted">{t('card.explore')}</span>}
      </div>
      <div className="bubble hand">{s.text}</div>
      <div className="acts">
        <button className="btn hand" disabled={busy || dim} onClick={onAccept}>
          {s.needs_confirm ? t('card.confirm') : t('card.accept')}
        </button>
        <button className="btn sm" disabled={busy || dim} onClick={onEdit}>{t('card.edit')}</button>
        <button className="btn sm ghost" disabled={busy || dim} onClick={onIgnore}>{t('card.ignore')}</button>
        <button className="btn sm ghost" disabled={busy || dim} onClick={onNotRelevant}>{t('card.notRelevant')}</button>
      </div>
    </article>
  );
}
