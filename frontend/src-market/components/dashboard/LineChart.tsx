import { motion } from 'framer-motion';
import { useState } from 'react';
import type { DailyMetric } from '@/types';

type LineChartProps = {
  data: DailyMetric[];
  field: 'buyers' | 'revenue' | 'conversion_rate';
  stroke: string;
  fill: string;
};

export const LineChart = ({ data, field, stroke, fill }: LineChartProps) => {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  if (!data.length) {
    return (
      <div className="grid h-72 place-items-center rounded-[1.8rem] border border-dashed border-white/12 bg-black/25 text-sm text-white/45">
        Run a simulation to visualize how the market responds over time.
      </div>
    );
  }

  const width = 720;
  const height = 280;
  const padding = 24;
  const values = data.map((entry) => entry[field] as number);
  const maxValue = Math.max(...values, 1);
  const minValue = Math.min(...values, 0);
  const span = maxValue - minValue || 1;
  const seriesColor = field === 'revenue' ? '#FF6B2B' : '#00D4FF';
  const gradientId = `line-chart-fill-${field}`;
  const glowId = `line-chart-glow-${field}`;

  const coordinates = values
    .map((value, index) => {
      const x = padding + (index * (width - padding * 2)) / Math.max(data.length - 1, 1);
      const y = height - padding - ((value - minValue) / span) * (height - padding * 2);
      return { x, y };
    });

  const points = coordinates.map((point) => `${point.x},${point.y}`).join(' ');
  const linePath = coordinates.length
    ? `M ${coordinates[0].x} ${coordinates[0].y} ${coordinates.slice(1).map((point) => `L ${point.x} ${point.y}`).join(' ')}`
    : '';
  const areaPath = coordinates.length
    ? `M ${coordinates[0].x} ${height - padding} L ${coordinates[0].x} ${coordinates[0].y} ${coordinates
      .slice(1)
      .map((point) => `L ${point.x} ${point.y}`)
      .join(' ')} L ${coordinates[coordinates.length - 1].x} ${height - padding} Z`
    : '';
  const latestValue = values[values.length - 1] ?? 0;
  const activeIndex = hoveredIndex;
  const activeCoordinate = activeIndex !== null ? coordinates[activeIndex] : null;
  const activeValue = activeIndex !== null ? values[activeIndex] : null;
  const gridLinesX = Array.from(
    { length: Math.floor((width - padding * 2) / 50) + 1 },
    (_, index) => padding + index * 50,
  );
  const gridLinesY = Array.from(
    { length: Math.floor((height - padding * 2) / 50) + 1 },
    (_, index) => padding + index * 50,
  );
  const yTicks = Array.from({ length: 5 }, (_, index) => maxValue - (span / 4) * index);

  return (
    <div className="glass-card rounded-[1.8rem] p-4">
      <svg viewBox={`0 0 ${width} ${height}`} className="h-72 w-full">
        <defs>
          <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={seriesColor} stopOpacity="0.3" />
            <stop offset="100%" stopColor={seriesColor} stopOpacity="0" />
          </linearGradient>
          <filter id={glowId}>
            <feGaussianBlur stdDeviation="4" />
          </filter>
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
            stroke="rgba(255,255,255,0.04)"
          />
        ))}

        {gridLinesY.map((y) => (
          <line
            key={`grid-y-${y}`}
            x1={padding}
            x2={width - padding}
            y1={y}
            y2={y}
            stroke="rgba(255,255,255,0.04)"
          />
        ))}

        <line
          x1={padding}
          x2={padding}
          y1={padding}
          y2={height - padding}
          stroke="rgba(255,255,255,0.08)"
        />
        <line
          x1={padding}
          x2={width - padding}
          y1={height - padding}
          y2={height - padding}
          stroke="rgba(255,255,255,0.08)"
        />

        {yTicks.map((tick, index) => {
          const y = height - padding - ((tick - minValue) / span) * (height - padding * 2);
          return (
            <text
              key={`tick-${index}`}
              x={padding - 8}
              y={y + 4}
              textAnchor="end"
              fill="rgba(255,255,255,0.4)"
              fontSize="10.4"
              fontFamily="JetBrains Mono, monospace"
            >
              {tick.toFixed(field === 'revenue' ? 0 : 1)}
            </text>
          );
        })}

        <motion.path
          d={areaPath}
          fill={`url(#${gradientId})`}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 1.8, ease: 'easeOut' }}
        />

        <path
          d={linePath}
          fill="none"
          stroke={seriesColor}
          strokeWidth="8"
          opacity="0.15"
          filter={`url(#${glowId})`}
        />
        <motion.path
          d={linePath}
          fill="none"
          stroke={seriesColor}
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 1.4, ease: 'easeOut' }}
        />

        {coordinates.map((point, index) => (
          <circle
            key={`${data[index].day}-${field}`}
            cx={point.x}
            cy={point.y}
            r={hoveredIndex === index ? 6 : 3.5}
            fill="#07070F"
            stroke={seriesColor}
            strokeWidth={2}
            onMouseEnter={() => setHoveredIndex(index)}
            onMouseLeave={() => setHoveredIndex(null)}
          />
        ))}

        {activeCoordinate && activeValue !== null ? (
          <g transform={`translate(${Math.min(activeCoordinate.x + 10, width - 120)}, ${Math.max(activeCoordinate.y - 42, 10)})`}>
            <rect
              width="110"
              height="34"
              rx="8"
              fill="rgba(7,7,15,0.92)"
              stroke="rgba(0,212,255,0.3)"
            />
            <text
              x="10"
              y="22"
              fill="rgba(255,255,255,0.9)"
              fontSize="11"
              fontFamily="JetBrains Mono, monospace"
            >
              {activeValue.toFixed(field === 'revenue' ? 0 : 2)}
            </text>
          </g>
        ) : null}

        {coordinates.map((point, index) => (
          <text
            key={`x-day-${data[index].day}`}
            x={point.x}
            y={height - 8}
            textAnchor="middle"
            fill="rgba(255,255,255,0.4)"
            fontSize="10.4"
            fontFamily="JetBrains Mono, monospace"
          >
            D{data[index].day}
          </text>
        ))}
      </svg>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs uppercase tracking-[0.22em] text-white/38">
        <span className="rounded-full border border-white/10 bg-black/20 px-3 py-1.5 text-[0.68rem] tracking-[0.2em] text-white/55">
          Latest {latestValue.toFixed(field === 'revenue' ? 0 : 1)}
        </span>
        {data.map((entry) => (
          <span key={entry.day}>Day {entry.day}</span>
        ))}
      </div>
    </div>
  );
};
