import { motion } from 'framer-motion';
import type { DailyMetric } from '@/types';

type LineChartProps = {
  data: DailyMetric[];
  field: 'buyers' | 'revenue' | 'conversion_rate';
  stroke: string;
  fill: string;
};

export const LineChart = ({ data, field, stroke, fill }: LineChartProps) => {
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
  const glowId = `line-chart-glow-${field}`;

  const coordinates = values
    .map((value, index) => {
      const x = padding + (index * (width - padding * 2)) / Math.max(data.length - 1, 1);
      const y = height - padding - ((value - minValue) / span) * (height - padding * 2);
      return { x, y };
    });

  const points = coordinates.map((point) => `${point.x},${point.y}`).join(' ');
  const areaPoints = `${padding},${height - padding} ${points} ${width - padding},${height - padding}`;
  const latestPoint = coordinates[coordinates.length - 1];
  const latestValue = values[values.length - 1] ?? 0;

  return (
    <div className="glass-card rounded-[1.8rem] p-4">
      <svg viewBox={`0 0 ${width} ${height}`} className="h-72 w-full">
        <defs>
          <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={fill} stopOpacity="0.35" />
            <stop offset="100%" stopColor={fill} stopOpacity="0.02" />
          </linearGradient>
          <linearGradient id="chart-fill-scan" x1="0" x2="1" y1="0" y2="0">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0" />
            <stop offset="50%" stopColor="#ffffff" stopOpacity="1" />
            <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
          </linearGradient>
          <filter id={glowId}>
            <feGaussianBlur stdDeviation="5" result="coloredBlur" />
            <feMerge>
              <feMergeNode in="coloredBlur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        <motion.rect
          x={padding}
          y={padding}
          width={Math.max(width - padding * 2, 0)}
          height={Math.max(height - padding * 2, 0)}
          fill="url(#chart-fill-scan)"
          opacity={0.08}
          initial={{ x: padding - 120 }}
          animate={{ x: width - padding }}
          transition={{ duration: 4.5, repeat: Infinity, repeatDelay: 1.2, ease: 'easeInOut' }}
        />

        {[0.2, 0.4, 0.6, 0.8].map((ratio) => (
          <line
            key={ratio}
            x1={padding}
            x2={width - padding}
            y1={padding + (height - padding * 2) * ratio}
            y2={padding + (height - padding * 2) * ratio}
            stroke="rgba(255,255,255,0.08)"
            strokeDasharray="5 8"
          />
        ))}

        <motion.polyline
          points={areaPoints}
          fill={`url(#${gradientId})`}
          stroke="none"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.6, ease: 'easeOut' }}
        />
        <motion.polyline
          points={points}
          fill="none"
          stroke={stroke}
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
          filter={`url(#${glowId})`}
          initial={{ pathLength: 0, opacity: 0.5 }}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: 0.9, ease: 'easeOut' }}
        />

        {coordinates.map((point, index) => (
          <motion.circle
            key={`${data[index].day}-${field}`}
            cx={point.x}
            cy={point.y}
            r={index === coordinates.length - 1 ? 5.4 : 3.4}
            fill={stroke}
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ duration: 0.3, delay: index * 0.03 }}
          />
        ))}

        {latestPoint ? (
          <>
            <motion.circle
              cx={latestPoint.x}
              cy={latestPoint.y}
              r="8"
              fill="none"
              stroke={stroke}
              strokeWidth="1.5"
              initial={{ opacity: 0.8, scale: 0.6 }}
              animate={{ opacity: [0.75, 0, 0.75], scale: [0.6, 2.3, 0.6] }}
              transition={{ duration: 2.6, repeat: Infinity, ease: 'easeOut' }}
            />
            <motion.circle
              cx={latestPoint.x}
              cy={latestPoint.y}
              r="13"
              fill="none"
              stroke={stroke}
              strokeWidth="1"
              initial={{ opacity: 0.6, scale: 0.8 }}
              animate={{ opacity: [0.45, 0, 0.45], scale: [0.8, 2.8, 0.8] }}
              transition={{ duration: 3.1, repeat: Infinity, ease: 'easeOut', delay: 0.4 }}
            />
            <line
              x1={latestPoint.x}
              x2={latestPoint.x}
              y1={padding}
              y2={height - padding}
              stroke="rgba(255,255,255,0.14)"
              strokeDasharray="4 8"
            />
          </>
        ) : null}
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
