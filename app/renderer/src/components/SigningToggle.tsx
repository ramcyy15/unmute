import { Hand } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Switch } from '@/components/ui/switch';

// On/off toggle for signing: yellow when on, with a pulsing dot. The whole pill is clickable.
export function SigningToggle({ signing, onToggle, disabled, className }: {
  signing: boolean; onToggle: () => void; disabled?: boolean; className?: string;
}) {
  return (
    <label
      className={cn(
        'flex h-11 min-w-48 cursor-pointer select-none items-center gap-2.5 rounded-lg border px-3.5 transition-colors',
        signing ? 'border-foreground bg-primary' : 'bg-card hover:bg-muted',
        disabled && 'pointer-events-none opacity-50',
        className,
      )}
    >
      <Hand className="size-4" />
      <span className="flex-1 text-sm font-semibold">Signing</span>
      {signing && <span className="size-2 animate-pulse rounded-full bg-foreground" aria-hidden />}
      <span className="w-6 text-xs font-medium tabular-nums">{signing ? 'On' : 'Off'}</span>
      <Switch checked={signing} onCheckedChange={() => onToggle()} disabled={disabled} aria-label="Signing"
              className="data-[state=checked]:bg-card" />
    </label>
  );
}
