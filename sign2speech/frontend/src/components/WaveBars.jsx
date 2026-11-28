export default function WaveBars({ active, n = 20 }) {
  return (
    <div className={'wave' + (active ? ' on' : '')} aria-hidden="true">
      {Array.from({ length: n }, (_, i) => <i key={i} style={{ '--i': i }} />)}
    </div>
  );
}
