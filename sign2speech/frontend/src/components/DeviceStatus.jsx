// [P2] Wearable status: online dot, camera/mic toggles (both ways), signal strength.
import { useStore, toast } from '../state/store.js';
import * as API from '../api/endpoints.js';
import { Chip } from './ui.jsx';
import { useT } from '../i18n/index.js';

const bars = (rssi) => (rssi == null ? 0 : rssi > -55 ? 4 : rssi > -65 ? 3 : rssi > -75 ? 2 : 1);

export default function DeviceStatus({ compact }) {
  const t = useT();
  const { device: d } = useStore();
  const toggle = (k) => API.device.control({ camera_on: d.camera_on, mic_on: d.mic_on, [k]: !d[k] })
    .catch((e) => toast({ kind: 'error', text: e.message }));
  return (
    <div className="device">
      <span className={'dot' + (d.online ? ' on' : '')} />
      <span className="small">{d.online ? t('dev.online') : t('dev.offline')}</span>
      <span className="rssi" title={d.rssi != null ? `${d.rssi} dBm` : ''}>
        {[1, 2, 3, 4].map((i) => <i key={i} className={i <= bars(d.rssi) ? 'on' : ''} style={{ height: 4 + i * 3 }} />)}
      </span>
      {!compact && d.online && (
        <>
          <Chip on={d.camera_on} onClick={() => toggle('camera_on')}>📷 {t('dev.camera')}</Chip>
          <Chip on={d.mic_on} onClick={() => toggle('mic_on')}>🎙 {t('dev.mic')}</Chip>
        </>
      )}
    </div>
  );
}
