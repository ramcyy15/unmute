import { ArrowRight } from 'lucide-react';
import logo from '@assets/Logo.png';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

type Props = {
  backendReady: boolean;
  onStart: () => void;
};

/** First screen on launch: logo eases in, then the title and the Start button. */
export function Welcome({ backendReady, onStart }: Props) {
  return (
    <main className="flex h-full flex-col items-center justify-center gap-6 px-6 text-center select-none">
      <img
        src={logo}
        alt="Unmute logo"
        draggable={false}
        className="size-40 animate-logo-in drop-shadow-[0_12px_32px_rgba(10,10,10,0.08)]"
      />

      <div className="flex flex-col items-center gap-2">
        <h1 className="animate-rise-in text-[22px] font-semibold tracking-[-0.01em] [animation-delay:250ms]">
          Welcome to Unmute
        </h1>
        <p className="max-w-sm animate-rise-in text-xs text-muted-foreground [animation-delay:350ms]">
          Sign to your camera. Unmute speaks for you in any call.
        </p>
      </div>

      <Button size="lg" onClick={onStart} autoFocus className="animate-rise-in min-w-40 [animation-delay:450ms]">
        Start
        <ArrowRight />
      </Button>

      <p className="flex animate-rise-in items-center gap-2 text-[11px] text-muted-foreground [animation-delay:550ms]">
        <span
          className={cn('size-1.5 rounded-full', backendReady ? 'bg-green-600' : 'animate-pulse bg-primary-hover')}
          aria-hidden
        />
        {backendReady ? 'Camera and sign model ready' : 'Preparing camera and sign model…'}
      </p>
    </main>
  );
}
