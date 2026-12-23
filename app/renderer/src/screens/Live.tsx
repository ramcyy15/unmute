import { useEffect } from 'react';
import { Area, AreaChart, ReferenceLine, YAxis } from 'recharts';
import {
  Activity, Eraser, Hand, Keyboard, MessageSquareText, Sparkles, Trash2, TriangleAlert, VolumeX,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Backend, Sentence } from '@/hooks/useBackend';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ChartContainer, type ChartConfig } from '@/components/ui/chart';
import { SigningToggle } from '@/components/SigningToggle';
import { Switch } from '@/components/ui/switch';
import { HoverCard, HoverCardContent, HoverCardTrigger } from '@/components/ui/hover-card';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { CameraView, cameraState } from '@/components/CameraView';

const chartConfig: ChartConfig = { confidence: { label: 'Confidence', color: '#0A0A0A' } };

export function Live({ backend }: { backend: Backend }) {
  const { status, settings, toggle, clearSigns } = backend;
  const state = cameraState(backend);
  const signing = state === 'signing';

  // Space toggles signing and C clears the words, unless typing in a control.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.closest('button, input, select, [role=slider], [role=combobox], [role=switch]')) return;
      if (e.code === 'Space' && !e.ctrlKey && !e.repeat) { e.preventDefault(); toggle(); }
      if (e.key.toLowerCase() === 'c' && !e.ctrlKey) clearSigns();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [toggle, clearSigns]);

  return (
    <div className="flex min-h-full flex-col gap-5">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-[-0.01em]">Live</h1>
          <p className="mt-0.5 text-xs text-muted-foreground">Sign to the camera. Unmute speaks for you in any call app.</p>
        </div>
        {status?.muted && (
          <span className="flex items-center gap-1.5 rounded-md border bg-muted px-2.5 py-1 text-xs font-medium">
            <VolumeX className="size-3.5" /> Voice muted
          </span>
        )}
      </header>

      <div className="grid flex-1 gap-4 min-[1100px]:grid-cols-[minmax(0,1.6fr)_minmax(320px,1fr)]">
        {/* Camera */}
        <Card className="flex flex-col gap-3 self-start p-3">
          <CameraView backend={backend} />
          <div className="flex flex-wrap items-center justify-between gap-3 px-1">
            <div>
              <div className="text-sm font-semibold">Camera</div>
              <div className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground tabular-nums">
                <span>{status ? `${Math.round(status.fps)} fps` : '—'}</span>
                <span aria-hidden>·</span>
                <Hand className={cn('size-3.5', status?.hands ? 'text-foreground' : 'text-muted-foreground')} />
                <span>{status?.hands ? 'Hands visible' : 'No hands'}</span>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <HotkeyHint hotkey={backend.hotkey} />
              <SigningToggle signing={signing} onToggle={toggle} disabled={state === 'starting' || state === 'unavailable'} />
            </div>
          </div>
        </Card>

        <div className="flex min-h-0 flex-col gap-4">
          {/* Now signing */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle><Hand />Now signing</CardTitle>
                <CardDescription>{signing ? 'Lower your hands to speak the sentence.' : 'Turn on Signing to begin.'}</CardDescription>
              </div>
              <div className="flex items-center gap-1">
                <Button variant="ghost" size="sm" onClick={clearSigns} disabled={!status?.glosses.length}>
                  <Eraser />Clear
                </Button>
                <label className={cn('flex cursor-pointer items-center gap-2 rounded-md px-2 py-1 text-xs font-medium hover:bg-muted', (state === 'starting' || state === 'unavailable') && 'pointer-events-none opacity-50')}>
                  {signing ? 'On' : 'Off'}
                  <Switch checked={signing} onCheckedChange={() => toggle()} disabled={state === 'starting' || state === 'unavailable'} aria-label="Signing" />
                </label>
              </div>
            </CardHeader>
            <CardContent>
              <Guess backend={backend} />
              <div className="mt-4 flex min-h-8 flex-wrap items-center gap-2">
                {status?.glosses.length ? (
                  status.glosses.map((g, i) => (
                    <span key={`${i}-${g}`} className="animate-pop rounded-md border bg-muted px-2.5 py-1 text-[13px] font-semibold">{g}</span>
                  ))
                ) : (
                  <span className="text-xs text-muted-foreground">Accepted signs appear here.</span>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Confidence */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle><Activity />Confidence</CardTitle>
                <CardDescription className="tabular-nums">
                  Last 15 s · signs count above {Math.round((settings?.threshold ?? 0.6) * 100)}%
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent className="pt-2">
              <ChartContainer config={chartConfig} className="h-24">
                <AreaChart data={backend.history} margin={{ top: 4, right: 4, bottom: 0, left: 4 }}>
                  <defs>
                    <linearGradient id="conf-fill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#FACC15" stopOpacity={0.55} />
                      <stop offset="100%" stopColor="#FACC15" stopOpacity={0.05} />
                    </linearGradient>
                  </defs>
                  <YAxis domain={[0, 1]} hide />
                  <ReferenceLine y={settings?.threshold ?? 0.6} stroke="#0A0A0A" strokeDasharray="4 4" strokeOpacity={0.5} />
                  <Area dataKey="confidence" type="monotone" stroke="var(--color-confidence)" strokeWidth={1.5} fill="url(#conf-fill)" isAnimationActive={false} />
                </AreaChart>
              </ChartContainer>
            </CardContent>
          </Card>

          {/* Said */}
          <Transcript backend={backend} />
        </div>
      </div>
    </div>
  );
}

function Guess({ backend }: { backend: Backend }) {
  const { status, settings } = backend;
  // Below 25% the model is only guessing (hands resting or moving between signs): don't show noise.
  const watching = !!status?.active && !!status.hands;
  const show = watching && !!status!.top && status!.top !== 'none' && status!.prob >= 0.25;
  const pct = show ? Math.round(status!.prob * 100) : 0;
  const sure = show && status!.prob >= (settings?.threshold ?? 0.6);
  return (
    <div>
      <div className="flex items-baseline justify-between">
        {show ? (
          <span className="text-[22px] font-semibold tracking-[-0.01em] uppercase">{status!.top}</span>
        ) : (
          <span className="text-[22px] font-semibold tracking-[-0.01em] text-muted-foreground">{watching ? 'Watching…' : '—'}</span>
        )}
        <span className="text-xs text-muted-foreground tabular-nums">{show ? `${pct}%` : ''}</span>
      </div>
      <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted">
        <div className={cn('h-full transition-[width] duration-100', sure ? 'bg-primary' : 'bg-muted-foreground')} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function HotkeyHint({ hotkey }: { hotkey: string }) {
  return (
    <HoverCard>
      <HoverCardTrigger asChild>
        <button className="flex cursor-default items-center gap-1.5 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted" aria-label="Keyboard shortcuts">
          <Keyboard className="size-4" />
          <span className="max-[1250px]:hidden">{hotkey}</span>
        </button>
      </HoverCardTrigger>
      <HoverCardContent align="end">
        <div className="mb-1.5 font-semibold">Keyboard shortcuts</div>
        <ul className="space-y-1 text-muted-foreground">
          <li><Kbd>{hotkey}</Kbd> start or stop signing, even while Zoom or Discord is in front</li>
          <li><Kbd>Space</Kbd> start or stop signing in this window</li>
          <li><Kbd>C</Kbd> clear the current signs</li>
        </ul>
      </HoverCardContent>
    </HoverCard>
  );
}

function Kbd({ children }: { children: React.ReactNode }) {
  return <kbd className="mr-1 rounded border border-b-2 bg-card px-1.5 py-px text-[11px] font-medium text-foreground">{children}</kbd>;
}

function Transcript({ backend }: { backend: Backend }) {
  const { sentences, clearTranscript } = backend;
  return (
    <Card className="flex h-80 shrink-0 flex-col">
      <CardHeader>
        <div>
          <CardTitle><MessageSquareText />Said</CardTitle>
          <CardDescription>{sentences.length ? `${sentences.length} sentence${sentences.length > 1 ? 's' : ''}` : 'Nothing yet'}</CardDescription>
        </div>
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="ghost" size="sm" disabled={!sentences.length}><Trash2 />Clear</Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle><Trash2 />Clear the transcript?</AlertDialogTitle>
              <AlertDialogDescription>This removes the {sentences.length} sentences shown here. It cannot be undone.</AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Cancel</AlertDialogCancel>
              <AlertDialogAction onClick={clearTranscript}>Clear transcript</AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </CardHeader>
      <CardContent className="min-h-0 flex-1 overflow-y-auto pt-2">
        {sentences.length ? (
          <ol className="divide-y">
            {sentences.map((s) => <SentenceRow key={s.id} s={s} />)}
          </ol>
        ) : (
          <p className="text-xs text-muted-foreground">Finished sentences appear here, with how fast the voice started.</p>
        )}
      </CardContent>
    </Card>
  );
}

function SentenceRow({ s }: { s: Sentence }) {
  const gemini = s.sentence_source.startsWith('gemini');
  return (
    <li className="animate-pop py-2.5 first:pt-0">
      <div className="text-[15px] font-medium">{s.sentence}</div>
      <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-muted-foreground tabular-nums">
        <span>{s.glosses.join(' · ')}</span>
        <span aria-hidden>·</span>
        <span className="flex items-center gap-1">
          {gemini ? <Sparkles className="size-3" /> : <TriangleAlert className="size-3" />}
          {gemini ? 'Gemini' : 'Gemini unavailable, words spoken as signed'}
        </span>
        <span aria-hidden>·</span>
        <span className="flex items-center gap-1">
          {s.muted ? <><VolumeX className="size-3" />Muted</> : `Voice after ${s.wait_ms ?? 0} ms`}
        </span>
        <span className="ml-auto">{s.at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
      </div>
    </li>
  );
}
