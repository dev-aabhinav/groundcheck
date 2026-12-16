import type { Bin } from "@/lib/data";

const SIZE = 260;
const PAD = { left: 40, bottom: 36, top: 10, right: 10 };

/**
 * Reliability diagram. For claims where the verifier said it was, say, 80%
 * sure, how often was it right? A perfectly calibrated model sits on the
 * dashed diagonal. Dots below it are over-confident.
 *
 * SVG with a fixed viewBox keeps the chart square (both axes are
 * probabilities, so equal scales matter) while it scales to the container.
 */
export function CalibrationChart({ bins }: { bins: Bin[] }) {
  const x = (v: number) => PAD.left + v * SIZE;
  const y = (v: number) => PAD.top + (1 - v) * SIZE;
  const ticks = [0, 0.5, 1];
  const used = bins.filter((b) => b.count > 0 && b.accuracy !== null && b.mean_confidence !== null);
  return (
    <svg
      viewBox={`0 0 ${PAD.left + SIZE + PAD.right} ${PAD.top + SIZE + PAD.bottom}`}
      className="w-full max-w-sm text-zinc-500 dark:text-zinc-400"
      role="img"
      aria-label="Reliability diagram: accuracy against the verifier's stated confidence"
    >
      {ticks.map((t) => (
        <g key={t}>
          <line x1={x(0)} x2={x(1)} y1={y(t)} y2={y(t)} className="stroke-zinc-200 dark:stroke-zinc-700" />
          <line x1={x(t)} x2={x(t)} y1={y(0)} y2={y(1)} className="stroke-zinc-200 dark:stroke-zinc-700" />
          <text x={x(0) - 6} y={y(t) + 4} textAnchor="end" fontSize="10" fill="currentColor">
            {t}
          </text>
          <text x={x(t)} y={y(0) + 14} textAnchor="middle" fontSize="10" fill="currentColor">
            {t}
          </text>
        </g>
      ))}
      <line
        x1={x(0)}
        y1={y(0)}
        x2={x(1)}
        y2={y(1)}
        strokeWidth="1.5"
        strokeDasharray="6 4"
        stroke="currentColor"
      />
      {used.map((b) => (
        <circle
          key={b.lower}
          cx={x(b.mean_confidence as number)}
          cy={y(b.accuracy as number)}
          r="5"
          className="fill-[#257de0] stroke-white dark:fill-[#338ced] dark:stroke-zinc-900"
          strokeWidth="2"
        >
          <title>
            {`Confidence ${b.lower.toFixed(1)}–${b.upper.toFixed(1)}: ${b.count} claims, stated ${(b.mean_confidence as number).toFixed(2)}, right ${(b.accuracy as number).toFixed(2)}`}
          </title>
        </circle>
      ))}
      <text x={x(0.5)} y={y(0) + 30} textAnchor="middle" fontSize="11" fill="currentColor">
        Stated confidence
      </text>
      <text
        transform={`translate(12 ${y(0.5)}) rotate(-90)`}
        textAnchor="middle"
        fontSize="11"
        fill="currentColor"
      >
        Share correct
      </text>
    </svg>
  );
}
