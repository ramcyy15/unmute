import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight, Camera, CircleAlert, CircleCheck, CircleDashed, ExternalLink, Hand, HandMetal, LoaderCircle, Mic, Package,
  PartyPopper, RefreshCw, Sparkles, Video, Volume2, type LucideIcon,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Backend, SetupItem, TutorialStep } from '@/hooks/useBackend';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { CameraView, cameraState } from '@/components/CameraView';
import { SigningToggle } from '@/components/SigningToggle';

// Steps come from backend/tutorial.json (hello message). Text placeholders are filled from live
// settings and the sign guide; steps with a goal tick themselves off as you do them.

const ICONS: Record<string, LucideIcon> = { Sparkles, Camera, Hand, HandMetal, Volume2, Mic, Video, PartyPopper, Package };
// Goals that need you in front of the camera show the live preview next to the text.
const CAMERA_GOALS = new Set(['hands', 'signing', 'gloss', 'sentence']);

type Props = { backend: Backend; onDone: () => void };

export function Tutorial({ backend, onDone }: Props) {
  const { tutorial, status, settings, guide, sentences, hotkey, toggle, setup, checkSetup } = backend;
  const [index, setIndex] = useState(0);
  const sentencesAtStep = useRef(sentences.length);

  useEffect(() => { sentencesAtStep.current = sentences.length; }, [index]); // eslint-disable-line react-hooks/exhaustive-deps

  // On the setup step, re-check the computer when it opens and every few seconds (e.g. after an install).
  const onSetupStep = tutorial[index]?.goal === 'setup';
  useEffect(() => {
    if (!onSetupStep) return;
    checkSetup();
    const timer = window.setInterval(checkSetup, 4000);
    return () => window.clearInterval(timer);
  }, [onSetupStep]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!tutorial.length) {
    return (
      <main className="flex h-full items-center justify-center gap-2 text-sm text-muted-foreground">
        <LoaderCircle className="size-4 animate-spin" />Loading the tutorial…
      </main>
    );
  }

  const step = tutorial[Math.min(index, tutorial.length - 1)];
  const last = index >= tutorial.length - 1;
  const sign = guide?.signs.find((s) => s.id === step.sign);
  const cable = !!status?.output?.startsWith('virtual mic');
  const vcam = status?.vcam ?? null;
  const withCamera = !!step.goal && CAMERA_GOALS.has(step.goal);
  const fill = (text: string) =>
    text
      .replaceAll('{hotkey}', hotkey)
      .replaceAll('{pause}', (settings?.pause ?? 0.9).toFixed(1))
      .replaceAll('{sign}', sign?.label ?? (step.sign ?? '').toUpperCase())
      .replaceAll('{note}', sign?.note ?? '')
      .replaceAll('{vcam}', vcam ?? 'OBS Virtual Camera');
  const body = fill(!cable && step.body_speaker ? step.body_speaker : !vcam && step.body_novcam ? step.body_novcam : step.body);
  const met = goalMet(step, backend, sign?.label, sentencesAtStep.current);
  const Icon = ICONS[step.icon] ?? Sparkles;
  const state = cameraState(backend);
  const next = () => (last ? onDone() : setIndex((i) => i + 1));

  return (
    <main className="flex h-full animate-fade-in items-center justify-center p-6">
      <Card className="flex h-[min(720px,calc(100vh-48px))] w-full max-w-[920px] flex-col p-6 shadow-float">
        {/* Progress */}
        <div className="flex items-center justify-between gap-4">
          <div className="flex flex-1 gap-1.5" aria-hidden>
            {tutorial.map((_, i) => (
              <span key={i} className={cn('h-1 flex-1 rounded-full', i <= index ? 'bg-primary' : 'bg-muted')} />
            ))}
          </div>
          <span className="text-xs text-muted-foreground tabular-nums">Step {index + 1} of {tutorial.length}</span>
        </div>

        <div className={cn('mt-6 grid min-h-0 flex-1 content-center items-center gap-6 overflow-y-auto', withCamera && 'min-[900px]:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]')}>
          {withCamera && <CameraView backend={backend} />}

          <div key={index} className={cn('flex animate-rise-in flex-col gap-4', !withCamera && 'items-center py-2 text-center')}>
            <span className="flex size-11 items-center justify-center rounded-lg border bg-primary">
              <Icon className="size-5" />
            </span>
            <div>
              <h1 className="text-[22px] font-semibold tracking-[-0.01em]">{fill(step.title)}</h1>
              <p className={cn('mt-2 text-sm leading-relaxed text-muted-foreground', !withCamera && 'max-w-lg')}>{body}</p>
            </div>

            {step.points && (
              <ul className="flex w-full max-w-2xl flex-col gap-2 text-left">
                {step.points.map((pt, i) => {
                  const PointIcon = ICONS[pt.icon] ?? Sparkles;
                  return (
                    <li key={i} className="flex min-h-14 items-center gap-3 rounded-lg border bg-card px-3 py-2.5 text-[13px]">
                      <span className="flex size-7 shrink-0 items-center justify-center rounded-md border bg-muted"><PointIcon className="size-4" /></span>
                      {fill(pt.text)}
                    </li>
                  );
                })}
              </ul>
            )}
            {step.goal === 'setup' && <SetupList items={setup} />}

            {(step.goal === 'signing' || ((step.goal === 'gloss' || step.goal === 'sentence') && state !== 'signing')) && (
              <SigningToggle signing={state === 'signing'} onToggle={toggle} disabled={state === 'starting' || state === 'unavailable'} className="self-start" />
            )}
            {step.goal === 'gloss' && sign?.video && (
              <video key={sign.video} src={sign.video} autoPlay muted loop playsInline className="aspect-video w-full max-w-xs rounded-lg border bg-foreground object-contain" />
            )}
            {step.goal && (
              <p className={cn('flex items-center gap-2 text-[13px] font-medium', met ? 'text-foreground' : 'text-muted-foreground')}>
                {met ? <CircleCheck className="size-4" /> : <CircleDashed className="size-4" />}
                {met ? doneText(step, backend) : waitingText(step, backend)}
              </p>
            )}
          </div>
        </div>

        {/* Actions */}
        <div className="mt-6 flex items-center justify-between border-t pt-4">
          <Button variant="ghost" onClick={onDone}>Skip tutorial</Button>
          <Button size="lg" onClick={next} autoFocus className={cn('min-w-32', met && 'animate-pop')}>
            {last ? 'Finish' : 'Next'}
            <ArrowRight />
          </Button>
        </div>
      </Card>
    </main>
  );
}

function goalMet(step: TutorialStep, backend: Backend, signLabel: string | undefined, sentencesBefore: number) {
  const { status, sentences } = backend;
  switch (step.goal) {
    case 'hands': return !!status?.hands;
    case 'signing': return !!status?.active;
    case 'gloss': return !!signLabel && !!status?.glosses.includes(signLabel);
    case 'sentence': return sentences.length > sentencesBefore;
    case 'vcam': return !!status?.vcam;
    case 'cable': return !!status?.output?.startsWith('virtual mic');
    case 'setup': return backend.setup.length > 0 && backend.setup.every((it) => it.ok);
    default: return false;
  }
}

function waitingText(step: TutorialStep, backend: Backend) {
  const { status } = backend;
  switch (step.goal) {
    case 'hands': return 'Waiting for your hands';
    case 'signing': return 'Waiting for Signing to turn on';
    case 'gloss':
      if (!status?.active) return 'Turn on Signing first';
      return status.top && status.top !== 'none' && status.prob >= 0.25 ? `Seeing ${status.top.toUpperCase()} ${Math.round(status.prob * 100)}%` : 'Watching';
    case 'sentence': return status?.glosses.length ? 'Lower your hands to speak' : 'Sign something first';
    case 'vcam': return status?.vcam_error ? 'Unmute camera is not running' : 'Starting the Unmute camera';
    case 'cable': return 'VB-CABLE not found';
    case 'setup': {
      const missing = backend.setup.filter((it) => !it.ok);
      if (!backend.setup.length) return 'Checking your computer';
      return missing.some((it) => it.need === 'required')
        ? `Needed to sign: ${missing.filter((it) => it.need === 'required').map((it) => it.name).join(', ')}`
        : `Signing works. For calls, also install ${missing.map((it) => it.name).join(' and ')}`;
    }
    default: return '';
  }
}

function doneText(step: TutorialStep, backend: Backend) {
  if (step.goal === 'vcam') return `${backend.status?.vcam} is running`;
  if (step.goal === 'cable') return 'VB-CABLE found: the call hears Unmute directly';
  if (step.goal === 'setup') return 'Everything Unmute needs is on this computer';
  return 'Done';
}

function SetupList({ items }: { items: SetupItem[] }) {
  if (!items.length) {
    return <p className="flex items-center gap-2 text-[13px] text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />Checking your computer…</p>;
  }
  return (
    <div className="flex w-full max-w-2xl flex-col gap-2 text-left">
      {items.map((it) => (
        <div key={it.id} className="flex h-[68px] items-center gap-3 rounded-lg border bg-card px-3.5">
          {it.ok ? <CircleCheck className="size-4 shrink-0" /> : <CircleAlert className={cn('size-4 shrink-0', it.need === 'required' && 'text-destructive')} />}
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2 text-[13px] font-semibold">
              {it.name}
              <span className={cn('rounded border px-1.5 py-px text-[10px] font-medium uppercase tracking-wide', it.need === 'required' ? 'border-foreground' : 'text-muted-foreground')}>
                {it.need}
              </span>
            </div>
            <p className="mt-0.5 line-clamp-2 text-xs leading-snug text-muted-foreground" title={it.why}>{it.why}</p>
          </div>
          {it.ok ? (
            <span className="w-24 shrink-0 text-right text-xs font-medium">Installed</span>
          ) : it.url ? (
            <Button variant="outline" size="sm" onClick={() => window.unmute?.openExternal(it.url!)} className="w-24 shrink-0">
              <ExternalLink />Download
            </Button>
          ) : (
            <span className="w-24 shrink-0 text-right text-xs font-medium text-destructive">Not found</span>
          )}
        </div>
      ))}
      <p className="flex items-center justify-end gap-1.5 text-[11px] text-muted-foreground"><RefreshCw className="size-3" />Checked again every few seconds</p>
    </div>
  );
}
