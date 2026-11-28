import { useEffect } from 'react';
import { useStore, setState } from '../state/store.js';
import { audioUrl } from '../api/client.js';
import { useT } from '../i18n/index.js';

// Browsers block autoplay, so one tap unlocks audio. Then every speech.playing event is played here.
export default function EnableSound() {
  const t = useT();
  const { soundOn, audio } = useStore();

  useEffect(() => {
    if (!soundOn || !audio) return;
    if (audio.audio_url.startsWith('mock:')) {            // mock mode: browser voice instead of a wav
      const u = new SpeechSynthesisUtterance(audio.text);
      speechSynthesis.cancel(); speechSynthesis.speak(u);
      return;
    }
    const a = new Audio(audioUrl(audio.audio_url));
    a.play().catch(() => setState({ soundOn: false }));   // blocked again -> ask for a tap
  }, [audio?.at, soundOn]);

  const enable = () => {
    try { speechSynthesis.speak(new SpeechSynthesisUtterance('')); } catch { /* unsupported */ }
    new Audio('data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=').play().catch(() => {});
    setState({ soundOn: true });
  };
  return soundOn
    ? <span className="badge">🔊 {t('sound.on')}</span>
    : <button className="btn sm voice" onClick={enable}>🔈 {t('sound.enable')}</button>;
}
