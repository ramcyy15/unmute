import { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight, BookOpen, Camera, GraduationCap, CircleCheck, Hand, HandMetal, LoaderCircle, MessageSquareText, Search, Sun, VideoOff,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Backend, GuidePhrase, GuideSign } from '@/hooks/useBackend';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { SigningToggle } from '@/components/SigningToggle';
import { cameraState } from '@/components/CameraView';

// Everything on this page comes from the backend ("guide" message): the active model's signs,
// the practice sign combinations it can sign, sign notes and example clips. Gemini writes each
// sentence when you sign it; the row then shows what Unmute said. Progress is live.

const same = (a: string[], b: string[]) => a.length === b.length && a.every((x, i) => x === b[i]);

export function Guide({ backend, onTutorial }: { backend: Backend; onTutorial: () => void }) {
  const { guide, status, settings, sentences, models, hotkey, toggle } = backend;
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<string | null>(null);

  const buffer = status?.active ? status.glosses : [];
  const modelName = (models.find((m) => m.id === guide?.model)?.name ?? guide?.model ?? '').replace(/\s*\(.*\)$/, '');

  // Default selection: the first sign of the first phrase; reset if the model no longer has it.
  useEffect(() => {
    if (!guide) return;
    if (!selected || !guide.signs.some((s) => s.id === selected)) setSelected(guide.phrases[0]?.signs[0] ?? guide.signs[0]?.id ?? null);
  }, [guide, selected]);

  const phrases = useMemo(() => {
    if (!guide) return [];
    const q = query.trim().toLowerCase();
    const list = q
      ? guide.phrases.filter((p) => p.labels.some((l) => l.toLowerCase().includes(q)))
      : guide.phrases;
    // Phrases that match what you are signing right now move to the top.
    const progress = (p: GuidePhrase) => (buffer.length && buffer.length <= p.labels.length && same(buffer, p.labels.slice(0, buffer.length)) ? 0 : 1);
    return [...list].sort((a, b) => progress(a) - progress(b));
  }, [guide, query, buffer]);

  if (!guide) {
    return (
      <div className="flex h-full items-center justify-center gap-2 text-sm text-muted-foreground">
        <LoaderCircle className="size-4 animate-spin" />Loading the sign guide…
      </div>
    );
  }

  const sign = guide.signs.find((s) => s.id === selected) ?? null;
  const live = (id: string) => !!status?.active && status.top === id && status.prob >= (settings?.threshold ?? 0.6);
  const state = cameraState(backend);

  return (
    <div className="flex flex-col gap-5">
      <header className="flex items-start justify-between gap-4">
        <div>
        <h1 className="text-xl font-semibold tracking-[-0.01em]">Sign guide</h1>
        <p className="mt-0.5 text-xs text-muted-foreground">
          {guide.signs.length} signs and {guide.phrases.length} phrases for {modelName}. Turn on Signing and practise here: signs light up as Unmute sees them.
        </p>
        </div>
        <Button variant="outline" onClick={onTutorial}><GraduationCap />Quick tutorial</Button>
      </header>

      <div className="grid gap-4 min-[1100px]:grid-cols-[minmax(0,1.3fr)_minmax(340px,1fr)]">
        {/* Phrases */}
        <Card className="flex h-[640px] flex-col">
          <CardHeader>
            <div>
              <CardTitle><MessageSquareText />Practice sentences</CardTitle>
              <CardDescription>
                {phrases.length} of {guide.phrases.length} · Gemini writes the sentence · {sentences.length ? `${countDone(guide.phrases, sentences.map((s) => s.glosses))} done this session` : 'click a sign to see it'}
              </CardDescription>
            </div>
          </CardHeader>
          <div className="px-5 pt-3">
            <label className="flex h-9 items-center gap-2 rounded-md border bg-card px-3 focus-within:outline-[1.5px] focus-within:outline-ring">
              <Search className="size-4 text-muted-foreground" />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search signs"
                     className="h-full flex-1 bg-transparent text-[13px] outline-none placeholder:text-muted-foreground" />
            </label>
          </div>
          <CardContent className="min-h-0 flex-1 overflow-y-auto pt-2">
            {phrases.length ? (
              <ul className="divide-y">
                {phrases.map((p) => {
                  const matched = buffer.length && buffer.length <= p.labels.length && same(buffer, p.labels.slice(0, buffer.length)) ? buffer.length : 0;
                  const said = sentences.find((s) => same(s.glosses, p.labels))?.sentence;
                  return (
                    <li key={p.signs.join()} className={cn('flex flex-wrap items-center justify-between gap-3 py-2.5', matched > 0 && '-mx-2 rounded-md bg-primary/15 px-2')}>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {p.signs.map((id, i) => (
                          <span key={`${i}-${id}`} className="flex items-center gap-1.5">
                            {i > 0 && <ArrowRight className="size-3 text-muted-foreground" />}
                            <SignChip label={p.labels[i] ?? id.toUpperCase()} hit={i < matched} active={selected === id} onClick={() => setSelected(id)} />
                          </span>
                        ))}
                      </div>
                      {said && (
                        <span className="flex items-center gap-1.5 text-[13px] text-muted-foreground">
                          "{said}"
                          <CircleCheck className="size-4 text-foreground" aria-label="Done" />
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="pt-2 text-xs text-muted-foreground">No phrase matches "{query}".</p>
            )}
          </CardContent>
        </Card>

        <div className="flex flex-col gap-4">
          {/* Selected sign */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle><Hand />{sign?.label ?? 'Pick a sign'}</CardTitle>
                <CardDescription>{sign?.note ?? 'Copy the example clip from a Deaf signer.'}</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-3 pt-3">
              {sign && <SignVideo sign={sign} />}
              {sign && <LiveMeter sign={sign} backend={backend} />}
              <SigningToggle signing={state === 'signing'} onToggle={toggle} disabled={state === 'starting' || state === 'unavailable'} />
            </CardContent>
          </Card>

          {/* All signs */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle><BookOpen />All signs</CardTitle>
                <CardDescription>{guide.signs.length} signs this model knows</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="flex max-h-56 flex-wrap gap-1.5 overflow-y-auto pt-3">
              {guide.signs.map((s) => (
                <SignChip key={s.id} label={s.label} hit={live(s.id)} active={selected === s.id} onClick={() => setSelected(s.id)} small />
              ))}
            </CardContent>
          </Card>

          {/* How to */}
          <Card>
            <CardHeader><CardTitle><Camera />How to sign a sentence</CardTitle></CardHeader>
            <CardContent className="pt-3">
              <ol className="space-y-3">
                {[
                  { icon: Sun, text: 'Sit so your head, shoulders and both hands are in the picture, with light on your face.' },
                  { icon: Hand, text: `Turn on Signing, or press ${hotkey} from any app. The camera outline turns yellow.` },
                  { icon: HandMetal, text: 'Sign each word as a movement, at a steady pace. Signed words light up in the sentence.' },
                  { icon: MessageSquareText, text: `Lower your hands for about ${(settings?.pause ?? 0.9).toFixed(1)} s. Unmute speaks the sentence.` },
                ].map(({ icon: Icon, text }, i) => (
                  <li key={i} className="flex gap-3 text-[13px] leading-snug">
                    <span className="flex size-7 shrink-0 items-center justify-center rounded-md border bg-muted"><Icon className="size-4" /></span>
                    <span className="pt-1">{text}</span>
                  </li>
                ))}
              </ol>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

function countDone(phrases: GuidePhrase[], said: string[][]) {
  return phrases.filter((p) => said.some((g) => same(g, p.labels))).length;
}

function SignChip({ label, hit, active, onClick, small }: { label: string; hit: boolean; active: boolean; onClick: () => void; small?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'rounded-md border font-semibold transition-colors focus-visible:outline-[1.5px] focus-visible:outline-ring',
        small ? 'px-2 py-0.5 text-[12px]' : 'px-2.5 py-1 text-[13px]',
        hit ? 'border-foreground bg-primary' : 'bg-muted hover:border-foreground',
        active && !hit && 'border-foreground bg-card',
      )}
    >
      {label}
    </button>
  );
}

function SignVideo({ sign }: { sign: GuideSign }) {
  if (!sign.video) {
    return (
      <div className="flex aspect-video items-center justify-center gap-2 rounded-lg border bg-muted text-xs text-muted-foreground">
        <VideoOff className="size-4" />No example clip on this computer
      </div>
    );
  }
  return (
    <video key={sign.video} src={sign.video} autoPlay muted loop playsInline
           className="aspect-video w-full rounded-lg border bg-foreground object-contain" />
  );
}

function LiveMeter({ sign, backend }: { sign: GuideSign; backend: Backend }) {
  const { status, settings } = backend;
  const threshold = settings?.threshold ?? 0.6;
  const active = !!status?.active;
  const mine = active && status!.top === sign.id;
  const pct = mine ? Math.round(status!.prob * 100) : 0;
  const ok = mine && status!.prob >= threshold;
  return (
    <div>
      <div className="flex items-baseline justify-between text-xs">
        <span className="font-medium">
          {!active ? 'Turn on Signing to test this sign' : ok ? `Recognised: ${sign.label}` : mine ? 'Almost, keep the movement clear' : status?.hands ? `Seeing ${status.top && status.top !== 'none' ? status.top.toUpperCase() : 'nothing yet'}` : 'Show your hands'}
        </span>
        <span className="text-muted-foreground tabular-nums">{mine ? `${pct}%` : ''}</span>
      </div>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted">
        <div className={cn('h-full transition-[width] duration-100', ok ? 'bg-primary' : 'bg-muted-foreground')} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
