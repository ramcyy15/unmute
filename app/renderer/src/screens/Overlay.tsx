import { useEffect } from 'react';
import { Hand, Maximize2, Pause, Sparkles, TriangleAlert, WifiOff } from 'lucide-react';
import logo from '@assets/Logo.png';
import { cn } from '@/lib/utils';
import { useBackend } from '@/hooks/useBackend';
import { Switch } from '@/components/ui/switch';

/**
 * Floating mini view (its own always-on-top window, see src/main.js): shown while Unmute is in the
 * background, so the user can watch what it understands and says without leaving the call.
 * Drag it anywhere; the switch turns Signing on and off; the button brings Unmute back.
 */
export function Overlay() {
  const backend = useBackend();
  const { status, settings, sentences, connection, toggle } = backend;

  useEffect(() => {
    // The window is transparent: only the card is visible.
    document.documentElement.style.background = 'transparent';
    document.body.style.background = 'transparent';
  }, []);

  const connected = connection === 'connected' && !!status;
  const signing = !!status?.active;
  const threshold = settings?.threshold ?? 0.6;
  const showGuess = signing && !!status?.hands && !!status.top && status.top !== 'none' && status.prob >= 0.25;
  const last = sentences[0];

  return (
    <div className="h-full select-none p-2">
      <div className="flex h-full flex-col gap-2 rounded-xl border bg-card px-3.5 py-3 shadow-float [-webkit-app-region:drag]">
        {/* Top row: logo, state, controls */}
        <div className="flex items-center gap-2">
          <img src={logo} alt="" draggable={false} className="size-5" />
          <span className="text-[13px] font-semibold">Unmute</span>
          {!connected ? (
            <Badge className="bg-card text-muted-foreground"><WifiOff />Connecting</Badge>
          ) : signing ? (
            <Badge className="border-foreground bg-primary font-semibold"><Hand />Signing<span className="size-1.5 animate-pulse rounded-full bg-foreground" aria-hidden /></Badge>
          ) : (
            <Badge className="bg-card"><Pause />Paused</Badge>
          )}
          <div className="ml-auto flex items-center gap-2 [-webkit-app-region:no-drag]">
            <Switch checked={signing} onCheckedChange={() => toggle()} disabled={!connected} aria-label="Signing" />
            <button
              type="button"
              onClick={() => window.unmute?.showMain()}
              aria-label="Open Unmute"
              title="Open Unmute"
              className="flex size-7 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-[1.5px] focus-visible:outline-ring"
            >
              <Maximize2 className="size-4" />
            </button>
          </div>
        </div>

        {/* Middle row: accepted signs, or the current guess */}
        <div className="flex min-h-7 items-center gap-1.5 overflow-hidden">
          {status?.glosses.length ? (
            status.glosses.map((g, i) => (
              <span key={`${i}-${g}`} className="animate-pop shrink-0 rounded-md border bg-muted px-2 py-0.5 text-[12px] font-semibold">{g}</span>
            ))
          ) : null}
          {showGuess ? (
            <span className={cn('flex shrink-0 items-center gap-1.5 text-xs tabular-nums', status!.prob >= threshold ? 'font-semibold' : 'text-muted-foreground')}>
              {status!.top.toUpperCase()} {Math.round(status!.prob * 100)}%
            </span>
          ) : !status?.glosses.length ? (
            <span className="text-xs text-muted-foreground">
              {!connected ? 'Waiting for Unmute…' : signing ? (status?.hands ? 'Watching your signs…' : 'Show your hands to the camera') : `Turn on Signing to start`}
            </span>
          ) : null}
        </div>

        {/* Bottom row: what Unmute said last */}
        <div className="flex min-w-0 items-center gap-1.5 border-t pt-2 text-[13px]">
          {last ? (
            <>
              {last.sentence_source.startsWith('gemini') ? <Sparkles className="size-3.5 shrink-0" /> : <TriangleAlert className="size-3.5 shrink-0" />}
              <span className="truncate font-medium" title={last.sentence}>"{last.sentence}"</span>
              <span className="ml-auto shrink-0 text-[11px] text-muted-foreground tabular-nums">
                {last.muted ? 'muted' : `${last.wait_ms ?? 0} ms`}
              </span>
            </>
          ) : (
            <span className="text-xs text-muted-foreground">What Unmute says appears here.</span>
          )}
        </div>
      </div>
    </div>
  );
}

function Badge({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <span className={cn('flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] font-medium [&_svg]:size-3', className)}>
      {children}
    </span>
  );
}
