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
}: PrecisionChartProps) => {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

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
  const activeIndex = hoveredIndex ?? points.length - 1;
  const values = points.map((point) => point.value);
  const maxValue = Math.max(...values, 1);
  const minValue = Math.min(...values, 0);
  const span = maxValue - minValue || 1;
  const gradientId = `precision-fill-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  const scanId = `precision-scan-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  const coordinates = points.map((point, index) => {
    const x = padding + (index * (width - padding * 2)) / Math.max(points.length - 1, 1);
    const y = height - padding - ((point.value - minValue) / span) * (height - padding * 2);
    return { x, y };
  });
  const polylinePoints = coordinates.map((point) => `${point.x},${point.y}`).join(' ');
  const areaPath = buildAreaPath(coordinates, height, padding);
  const activePoint = points[activeIndex];
  const activeCoordinate = coordinates[activeIndex];
  const tickValues = Array.from({ length: 5 }, (_, index) => maxValue - (span / 4) * index);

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
        <svg viewBox={`0 0 ${width} ${height}`} className="h-[22rem] w-full">
          <defs>
            <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity="0.34" />
              <stop offset="100%" stopColor={color} stopOpacity="0.02" />
            </linearGradient>
            <linearGradient id={scanId} x1="0" x2="1" y1="0" y2="0">
              <stop offset="0%" stopColor="#ffffff" stopOpacity="0" />
              <stop offset="50%" stopColor="#ffffff" stopOpacity="1" />
              <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
            </linearGradient>
          </defs>

          <motion.rect
            x={padding}
            y={padding}
            width={Math.max(width - padding * 2, 0)}
            height={Math.max(height - padding * 2, 0)}
            fill={`url(#${scanId})`}
            opacity={0.07}
            initial={{ x: padding - 180 }}
            animate={{ x: width - padding }}
            transition={{ duration: 6, repeat: Infinity, repeatDelay: 1.8, ease: 'easeInOut' }}
          />

          {tickValues.map((tick) => {
            const y = height - padding - ((tick - minValue) / span) * (height - padding * 2);
            return (
              <g key={`${title}-${tick}`}>
                <line
                  x1={padding}
                  x2={width - padding}
                  y1={y}
                  y2={y}
                  stroke="rgba(255,255,255,0.08)"
                  strokeDasharray="5 10"
                />
                <text
                  x={padding - 12}
                  y={y + 4}
                  fill="rgba(255,255,255,0.38)"
                  fontSize="11"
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
            transition={{ duration: 0.7, ease: 'easeOut' }}
          />
          <motion.polyline
            points={polylinePoints}
            fill="none"
            stroke={color}
            strokeWidth="3.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.9, ease: 'easeOut' }}
          />

          {coordinates.map((point, index) => (
            <g key={`${title}-${points[index].label}`}>
              <circle
                cx={point.x}
                cy={point.y}
                r={activeIndex === index ? 8 : 5}
                fill={activeIndex === index ? '#ffffff' : color}
                stroke={color}
                strokeWidth={activeIndex === index ? 3 : 0}
                onMouseEnter={() => setHoveredIndex(index)}
              />
              <rect
                x={point.x - 18}
                y={padding}
                width={36}
                height={height - padding * 2}
                fill="transparent"
                onMouseEnter={() => setHoveredIndex(index)}
              />
            </g>
          ))}

          {activeCoordinate ? (
            <>
              <motion.circle
                cx={activeCoordinate.x}
                cy={activeCoordinate.y}
                r="10"
                fill="none"
                stroke={color}
                strokeWidth="1.5"
                initial={{ opacity: 0.7, scale: 0.6 }}
                animate={{ opacity: [0.72, 0, 0.72], scale: [0.6, 2.1, 0.6] }}
                transition={{ duration: 2.8, repeat: Infinity, ease: 'easeOut' }}
              />
              <motion.circle
                cx={activeCoordinate.x}
                cy={activeCoordinate.y}
                r="16"
                fill="none"
                stroke={color}
                strokeWidth="1"
                initial={{ opacity: 0.45, scale: 0.8 }}
                animate={{ opacity: [0.45, 0, 0.45], scale: [0.8, 2.6, 0.8] }}
                transition={{ duration: 3.2, repeat: Infinity, ease: 'easeOut', delay: 0.35 }}
              />
              <line
                x1={activeCoordinate.x}
                x2={activeCoordinate.x}
                y1={padding}
                y2={height - padding}
                stroke="rgba(255,255,255,0.15)"
                strokeDasharray="4 8"
              />
              <g transform={`translate(${Math.min(activeCoordinate.x + 12, width - 200)}, ${Math.max(activeCoordinate.y - 66, 24)})`}>
                <rect
                  width="176"
                  height="56"
                  rx="16"
                  fill="rgba(8,8,8,0.92)"
                  stroke="rgba(255,255,255,0.08)"
                />
                <text x="16" y="22" fill="rgba(255,255,255,0.45)" fontSize="11">
                  {activePoint.label}
                </text>
                <text x="16" y="40" fill="#ffffff" fontSize="18" fontWeight="600">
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
              fill="rgba(255,255,255,0.34)"
              fontSize="11"
              textAnchor="middle"
            >
              {points[index].label}
            </text>
          ))}
        </svg>
      </div>
    </div>
  );
};
