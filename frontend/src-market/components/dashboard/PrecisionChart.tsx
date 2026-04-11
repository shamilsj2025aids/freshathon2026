import { motion } from 'framer-motion';
import { useState } from 'react';

type PrecisionPoint = {
  label: string;
  value: number;
};

type PrecisionChartProps = {
  eyebrow: string;
  title: string;
  description: string;
  color: string;
  points: PrecisionPoint[];
  valueFormatter: (value: number) => string;
  chartHeight?: number;
};

const buildAreaPath = (coordinates: Array<{ x: number; y: number }>, height: number, padding: number) => {
  if (!coordinates.length) {
    return '';
  }

  const [first, ...rest] = coordinates;
  const line = rest.map((point) => `L ${point.x} ${point.y}`).join(' ');
  return [
    `M ${first.x} ${height - padding}`,
    `L ${first.x} ${first.y}`,
    line,
    `L ${coordinates[coordinates.length - 1].x} ${height - padding}`,
    'Z',
  ].join(' ');
};

export const PrecisionChart = ({
  eyebrow,
  title,
  description,
  color,
  points,
  valueFormatter,
  chartHeight = 352,
}: PrecisionChartProps) => {
  const [tooltip, setTooltip] = useState<{
    x: number;
    y: number;
    value: number;
    label: string;
  } | null>(null);

  if (!points.length) {
    return (
      <div className="glass-panel h-full rounded-[2rem] p-6">
        <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">{eyebrow}</p>
        <h3 className="mt-3 text-2xl font-semibold text-white">{title}</h3>
        <p className="mt-4 text-sm leading-7 text-white/55">{description}</p>
        <div className="mt-8 grid h-[22rem] place-items-center rounded-[1.6rem] border border-dashed border-white/12 bg-black/20 text-sm text-white/45">
          Run a simulation in the cockpit to populate this graph.
        </div>
      </div>
    );
  }

  const width = 920;
  const height = 360;
  const padding = 40;
  const activeIndex = points.length - 1;
  const values = points.map((point) => point.value);
  const maxValue = Math.max(...values, 1);
  const minValue = Math.min(...values, 0);
  const span = maxValue - minValue || 1;
  const gradientId = `precision-fill-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  const coordinates = points.map((point, index) => {
    const x = padding + (index * (width - padding * 2)) / Math.max(points.length - 1, 1);
    const y = height - padding - ((point.value - minValue) / span) * (height - padding * 2);
    return { x, y };
  });
  const linePath = coordinates.length
    ? `M ${coordinates[0].x} ${coordinates[0].y} ${coordinates.slice(1).map((point) => `L ${point.x} ${point.y}`).join(' ')}`
    : '';
  const areaPath = buildAreaPath(coordinates, height, padding);
  const activePoint = points[activeIndex];
  const activeCoordinate = coordinates[activeIndex];
  const tickValues = Array.from({ length: 5 }, (_, index) => maxValue - (span / 4) * index);
  const gridLinesX = Array.from(
    { length: Math.floor((width - padding * 2) / 50) + 1 },
    (_, index) => padding + index * 50,
  );
  const gridLinesY = Array.from(
    { length: Math.floor((height - padding * 2) / 50) + 1 },
    (_, index) => padding + index * 50,
  );
  const segmentColor = (index: number) => {
    if (index === 0) {
      return '#9CA3AF';
    }
    if (values[index] > values[index - 1]) {
      return '#15803D';
    }
    if (values[index] < values[index - 1]) {
      return '#B91C1C';
    }
    return '#9CA3AF';
  };

  return (
    <div className="glass-panel rounded-[2rem] p-6">
      <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">{eyebrow}</p>
          <h3 className="mt-3 text-2xl font-semibold text-white">{title}</h3>
          <p className="mt-4 max-w-3xl text-sm leading-7 text-white/55">{description}</p>
        </div>

        <div className="rounded-[1.5rem] border border-white/10 bg-black/25 px-4 py-4 text-right">
          <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/38">{activePoint.label}</p>
          <p className="mt-3 text-3xl font-semibold text-white">{valueFormatter(activePoint.value)}</p>
        </div>
      </div>

      <div className="mt-8 overflow-hidden rounded-[1.7rem] border border-white/8 bg-[linear-gradient(180deg,rgba(255,255,255,0.06),rgba(255,255,255,0.01))] p-4">
        <div className="relative">
          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="w-full"
            style={{ height: `${chartHeight}px` }}
            onMouseMove={(e) => {
              const rect = e.currentTarget.getBoundingClientRect();
              const mouseX = e.clientX - rect.left;
              const normalizedX = (mouseX / rect.width) * width;
              const index = Math.round(((normalizedX - padding) / Math.max(width - padding * 2, 1)) * (points.length - 1));
              const clamped = Math.max(0, Math.min(points.length - 1, index));
              const point = points[clamped];
              const safeSpan = maxValue - minValue || 1;
              setTooltip({
                x: padding + (clamped / Math.max(points.length - 1, 1)) * (width - padding * 2),
                y: height - padding - ((point.value - minValue) / safeSpan) * (height - padding * 2),
                value: point.value,
                label: point.label ?? String(clamped),
              });
            }}
            onMouseLeave={() => setTooltip(null)}
          >
            <defs>
              <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
                <stop offset="0%" stopColor="rgba(229,231,235,0.08)" stopOpacity="1" />
                <stop offset="100%" stopColor="rgba(229,231,235,0)" stopOpacity="1" />
              </linearGradient>
            </defs>

            <rect
              x={padding}
              y={padding}
              width={Math.max(width - padding * 2, 0)}
              height={Math.max(height - padding * 2, 0)}
              fill="#07070F"
            />

            {gridLinesX.map((x) => (
              <line
                key={`grid-x-${x}`}
                x1={x}
                x2={x}
                y1={padding}
                y2={height - padding}
                stroke="rgba(255,255,255,0.03)"
              />
            ))}

            {gridLinesY.map((y) => (
              <line
                key={`grid-y-${y}`}
                x1={padding}
                x2={width - padding}
                y1={y}
                y2={y}
                stroke="rgba(255,255,255,0.03)"
              />
            ))}

            <line
              x1={padding}
              x2={padding}
              y1={padding}
              y2={height - padding}
              stroke="rgba(255,255,255,0.05)"
            />
            <line
              x1={padding}
              x2={width - padding}
              y1={height - padding}
              y2={height - padding}
              stroke="rgba(255,255,255,0.05)"
            />

            {tickValues.map((tick) => {
              const y = height - padding - ((tick - minValue) / span) * (height - padding * 2);
              return (
                <g key={`${title}-${tick}`}>
                  <text
                    x={padding - 12}
                    y={y + 4}
                    fill="rgba(255,255,255,0.25)"
                    fontSize="9.6"
                    fontFamily="JetBrains Mono, monospace"
                    textAnchor="end"
                  >
                    {valueFormatter(tick)}
                  </text>
                </g>
              );
            })}

            <motion.path
              d={areaPath}
              fill={`url(#${gradientId})`}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 1.8, ease: 'easeOut' }}
            />

            <motion.path
              d={linePath}
              fill="none"
              stroke="#E5E7EB"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 1.4, ease: 'easeOut' }}
            />

            {coordinates.slice(1).map((point, index) => {
              const previous = coordinates[index];
              const color = segmentColor(index + 1);
              return (
                <path
                  key={`segment-${title}-${index}`}
                  d={`M ${previous.x} ${previous.y} L ${point.x} ${point.y}`}
                  fill="none"
                  stroke={color}
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeOpacity={1}
                />
              );
            })}

            {coordinates.map((point, index) => (
              <g key={`${title}-${points[index].label}`}>
                <circle
                  cx={point.x}
                  cy={point.y}
                  r={3}
                  fill={segmentColor(index)}
                />
              </g>
            ))}

            {activeCoordinate ? (
              <>
                <g transform={`translate(${Math.min(activeCoordinate.x + 12, width - 200)}, ${Math.max(activeCoordinate.y - 62, 18)})`}>
                  <rect
                    width="176"
                    height="52"
                    rx="8"
                    fill="rgba(7,7,15,0.92)"
                    stroke="rgba(255,255,255,0.18)"
                  />
                  <text
                    x="12"
                    y="20"
                    fill="rgba(255,255,255,0.55)"
                    fontSize="9.6"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {activePoint.label}
                  </text>
                  <text
                    x="12"
                    y="37"
                    fill="#ffffff"
                    fontSize="11.2"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {valueFormatter(activePoint.value)}
                  </text>
                </g>
              </>
            ) : null}

            {coordinates.map((point, index) => (
              <text
                key={`${title}-label-${points[index].label}`}
                x={point.x}
                y={height - 10}
                fill="rgba(255,255,255,0.25)"
                fontSize="9.6"
                fontFamily="JetBrains Mono, monospace"
                textAnchor="middle"
              >
                {points[index].label}
              </text>
            ))}
          </svg>
          {tooltip ? (
            <div
              style={{
                position: 'absolute',
                left: `${(tooltip.x / width) * 100}%`,
                top: `${(tooltip.y / height) * 100}%`,
                transform: 'translate(-50%, calc(-100% - 12px))',
                background: 'rgba(10,10,12,0.92)',
                border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: '8px',
                padding: '0.4rem 0.75rem',
                pointerEvents: 'none',
                zIndex: 10,
              }}
            >
              <div
                style={{
                  fontFamily: 'JetBrains Mono, monospace',
                  fontSize: '0.65rem',
                  color: 'rgba(255,255,255,0.4)',
                  letterSpacing: '0.1em',
                }}
              >
                {tooltip.label}
              </div>
              <div
                style={{
                  fontFamily: 'Bebas Neue, sans-serif',
                  fontSize: '1.1rem',
                  color: '#FFFFFF',
                }}
              >
                {valueFormatter(tooltip.value)}
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
