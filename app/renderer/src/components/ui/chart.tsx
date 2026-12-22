// shadcn/ui Chart (Recharts wrapper): series colours come from a config as CSS variables,
// so charts stay on the yellow / black palette.
import * as React from 'react';
import { ResponsiveContainer } from 'recharts';
import { cn } from '@/lib/utils';

export type ChartConfig = Record<string, { label: string; color: string }>;

export function ChartContainer({
  config,
  className,
  children,
  ...props
}: React.ComponentProps<'div'> & { config: ChartConfig; children: React.ReactElement }) {
  const style = Object.fromEntries(Object.entries(config).map(([key, v]) => [`--color-${key}`, v.color])) as React.CSSProperties;
  return (
    <div
      className={cn('w-full text-[11px] tabular-nums [&_.recharts-cartesian-axis-tick_text]:fill-muted-foreground', className)}
      style={style}
      {...props}
    >
      <ResponsiveContainer width="100%" height="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );
}
