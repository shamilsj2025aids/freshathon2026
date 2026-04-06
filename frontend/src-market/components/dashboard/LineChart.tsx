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
  const [tooltip, setTooltip] = useState<{
    x: number;
    y: number;
    value: number;
    label: string;
  } | null>(null);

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
  const gradientId = `line-chart-fill-${field}`;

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
  const dataPoints = data.map((entry, index) => ({
    label: `D${entry.day ?? index + 1}`,
    value: Number(entry[field] ?? 0),
  }));
  const gridLinesX = Array.from(
    { length: Math.floor((width - padding * 2) / 50) + 1 },
    (_, index) => padding + index * 50,
  );
  const gridLinesY = Array.from(
    { length: Math.floor((height - padding * 2) / 50) + 1 },
    (_, index) => padding + index * 50,
  );
  const yTicks = Array.from({ length: 5 }, (_, index) => maxValue - (span / 4) * index);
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
    <div className="glass-card rounded-[1.8rem] p-4">
      <div className="relative">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-72 w-full"
          onMouseMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            const mouseX = e.clientX - rect.left;
            const normalizedX = (mouseX / rect.width) * width;
            const index = Math.round(((normalizedX - padding) / Math.max(width - padding * 2, 1)) * (data.length - 1));
            const clamped = Math.max(0, Math.min(data.length - 1, index));
            const point = dataPoints[clamped];
            const safeSpan = maxValue - minValue || 1;
            setTooltip({
              x: padding + (clamped / Math.max(data.length - 1, 1)) * (width - padding * 2),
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

          {yTicks.map((tick, index) => {
            const y = height - padding - ((tick - minValue) / span) * (height - padding * 2);
            return (
              <text
                key={`tick-${index}`}
                x={padding - 8}
                y={y + 4}
                textAnchor="end"
                fill="rgba(255,255,255,0.25)"
                fontSize="9.6"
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
                key={`segment-${index}`}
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
            <circle
              key={`${data[index].day}-${field}`}
              cx={point.x}
              cy={point.y}
              r={3}
              fill={segmentColor(index)}
            />
          ))}

          {coordinates.map((point, index) => (
            <text
              key={`x-day-${data[index].day}`}
              x={point.x}
              y={height - 8}
              textAnchor="middle"
              fill="rgba(255,255,255,0.25)"
              fontSize="9.6"
              fontFamily="JetBrains Mono, monospace"
            >
              D{data[index].day}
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
              {field === 'revenue' ? tooltip.value.toFixed(0) : tooltip.value.toFixed(2)}
            </div>
          </div>
        ) : null}
      </div>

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
