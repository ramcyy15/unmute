import { BookOpen, Cable, Info, LoaderCircle, SlidersHorizontal, Speaker, TriangleAlert, Video, Wifi } from 'lucide-react';
import logo from '@assets/Logo.png';
import { cn } from '@/lib/utils';
import type { Backend } from '@/hooks/useBackend';
import {
  AlertDialog, AlertDialogAction, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader,
  AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';

export type View = 'live' | 'guide' | 'settings';

const NAV: { id: View; label: string; icon: typeof Video }[] = [
  { id: 'live', label: 'Live', icon: Video },
  { id: 'guide', label: 'Sign guide', icon: BookOpen },
  { id: 'settings', label: 'Settings', icon: SlidersHorizontal },
];

export function Sidebar({ view, onView, backend }: { view: View; onView: (v: View) => void; backend: Backend }) {
  return (
    <nav
      aria-label="Main"
      className={cn(
        'flex shrink-0 gap-1 border-border bg-muted',
        // desktop: left rail; narrow: bottom tab bar
        'max-[900px]:order-last max-[900px]:justify-around max-[900px]:border-t max-[900px]:px-2 max-[900px]:py-1.5',
        'min-[901px]:w-[220px] min-[901px]:flex-col min-[901px]:border-r min-[901px]:px-3 min-[901px]:py-5',
      )}
    >
      <div className="flex items-center gap-2.5 px-3 pb-5 text-lg font-semibold tracking-[-0.01em] max-[900px]:hidden">
        <img src={logo} alt="" className="size-7" draggable={false} />
        Unmute
      </div>

      {NAV.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          onClick={() => onView(id)}
          aria-current={view === id ? 'page' : undefined}
          className={cn(
            'relative flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 text-[13px] font-medium text-muted-foreground',
            'hover:bg-card hover:text-foreground focus-visible:outline-[1.5px] focus-visible:outline-ring',
            'max-[900px]:flex-col max-[900px]:gap-1 max-[900px]:text-[11px]',
            view === id && 'bg-card text-foreground ring-1 ring-border',
          )}
        >
          {view === id && (
            <span
              aria-hidden
              className="absolute rounded-full bg-primary min-[901px]:top-2 min-[901px]:bottom-2 min-[901px]:-left-3 min-[901px]:w-1 max-[900px]:-top-1.5 max-[900px]:right-3 max-[900px]:left-3 max-[900px]:h-[3px]"
            />
          )}
          <Icon className="size-[18px]" strokeWidth={1.8} />
          {label}
        </button>
      ))}

      <StatusBlock backend={backend} />
    </nav>
  );
}

function StatusBlock({ backend }: { backend: Backend }) {
  const { connection, status } = backend;
  const conn = {
    starting: { icon: LoaderCircle, text: 'Starting…', spin: true, tone: 'text-primary-hover' },
    connecting: { icon: LoaderCircle, text: 'Connecting…', spin: true, tone: 'text-primary-hover' },
    connected: { icon: Wifi, text: 'Connected', spin: false, tone: 'text-green-600' },
    stopped: { icon: TriangleAlert, text: 'Backend stopped', spin: false, tone: 'text-destructive' },
  }[connection];
  const ConnIcon = conn.icon;
  const output = status?.output ?? '';
  const isCable = output.startsWith('virtual mic');

  return (
    <div className="mt-auto flex flex-col gap-2 border-t px-3 pt-3 text-xs max-[900px]:hidden">
      <div className="flex items-center gap-2 font-medium">
        <ConnIcon className={cn('size-4', conn.tone, conn.spin && 'animate-spin')} />
        {conn.text}
      </div>
      {output && (
        <div className="flex items-start gap-2 text-[11px] leading-snug text-muted-foreground">
          {isCable ? <Cable className="mt-px size-3.5 shrink-0" /> : <Speaker className="mt-px size-3.5 shrink-0" />}
          <span className="flex-1">{isCable ? output.replace('virtual mic', 'Virtual mic') : 'Speaker mode'}</span>
          {!isCable && <VbCableInfo />}
        </div>
      )}
    </div>
  );
}

function VbCableInfo() {
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <button className="cursor-pointer rounded-sm text-muted-foreground hover:text-foreground" aria-label="About VB-CABLE">
          <Info className="size-3.5" />
        </button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle><Cable />VB-CABLE is not installed</AlertDialogTitle>
          <AlertDialogDescription>
            Unmute is playing its voice through your speakers, so your laptop microphone picks it up. That works, but
            the call hears room echo, and it does not work with headphones.
          </AlertDialogDescription>
          <AlertDialogDescription>
            For clean audio, install the free VB-CABLE driver from vb-audio.com and restart Unmute. Then choose
            "CABLE Output" as the microphone in Zoom, Meet or Discord. Unmute switches to it automatically.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogAction>Got it</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
