// A hand drawn as landmark points (like MediaPipe) with sound arcs coming off it: sign -> speech.
const TIPS = [[7, 25], [12, 10], [21, 6], [30, 11], [34, 24]];
export default function Logo({ size = 38 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
      <g stroke="var(--hand)" strokeWidth="3" strokeLinecap="round">
        {TIPS.map(([x, y], i) => <line key={i} x1="20" y1="40" x2={x} y2={y} />)}
      </g>
      <g fill="var(--ink)">
        <circle cx="20" cy="40" r="3.4" />
        {TIPS.map(([x, y], i) => (
          <g key={i}><circle cx={x} cy={y} r="2.8" /><circle cx={(20 + x) / 2} cy={(40 + y) / 2} r="2" /></g>
        ))}
      </g>
      <g stroke="var(--voice)" strokeWidth="3" strokeLinecap="round" fill="none">
        <path d="M39 18q4 6 0 12" /><path d="M43 13q7 11 0 22" />
      </g>
    </svg>
  );
}
