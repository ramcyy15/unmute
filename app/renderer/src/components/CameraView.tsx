import { useEffect, useRef } from 'react';
import { CameraOff, Hand, LoaderCircle, Pause } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Backend } from '@/hooks/useBackend';

// MediaPipe hand skeleton (21 points).
const HAND_EDGES: [number, number][] = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],
  [9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];

export type CameraState = 'starting' | 'unavailable' | 'paused' | 'signing';

export function cameraState(backend: Backend): CameraState {
  const { connection, status, frame } = backend;
  if (status?.camera === false) return 'unavailable';
  if (connection !== 'connected' || !status || !frame) return 'starting';
  return status.active ? 'signing' : 'paused';
}

const BADGE: Record<CameraState, { icon: typeof Hand; label: string; className: string; spin?: boolean }> = {
  starting: { icon: LoaderCircle, label: 'Starting camera', className: 'bg-card', spin: true },
  unavailable: { icon: CameraOff, label: 'Camera unavailable', className: 'bg-card text-destructive' },
  paused: { icon: Pause, label: 'Paused', className: 'bg-card' },
  signing: { icon: Hand, label: 'Signing', className: 'bg-primary border-foreground font-semibold' },
};

/** Webcam preview with the hand skeleton drawn on top and one state badge. */
export function CameraView({ backend }: { backend: Backend }) {
  const { frame } = backend;
  const state = cameraState(backend);
  const imgRef = useRef<HTMLImageElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const badge = BADGE[state];
  const BadgeIcon = badge.icon;

  useEffect(() => {
    const img = imgRef.current;
    const canvas = canvasRef.current;
    if (!img || !canvas) return;
    const draw = () => {
      const box = canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio;
      canvas.width = box.width * dpr;
      canvas.height = box.height * dpr;
      const ctx = canvas.getContext('2d')!;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!frame?.hands.length || !img.naturalWidth) return;
      // Match object-fit: contain.
      const scale = Math.min(canvas.width / img.naturalWidth, canvas.height / img.naturalHeight);
      const w = img.naturalWidth * scale, h = img.naturalHeight * scale;
      const ox = (canvas.width - w) / 2, oy = (canvas.height - h) / 2;
      const live = state === 'signing';
      for (const hand of frame.hands) {
        const pts = hand.map(([x, y]) => [ox + x * w, oy + y * h] as const);
        const path = () => {
          ctx.beginPath();
          for (const [a, b] of HAND_EDGES) { ctx.moveTo(...pts[a]); ctx.lineTo(...pts[b]); }
        };
        // dark outline under the line keeps it visible on any background
        ctx.lineCap = 'round';
        ctx.strokeStyle = 'rgba(10,10,10,.55)';
        ctx.lineWidth = 4.5 * dpr;
        path(); ctx.stroke();
        ctx.strokeStyle = live ? '#FACC15' : '#FFFFFF';
        ctx.lineWidth = 2.2 * dpr;
        path(); ctx.stroke();
        ctx.fillStyle = live ? '#FACC15' : '#FFFFFF';
        for (const [x, y] of pts) { ctx.beginPath(); ctx.arc(x, y, 2.6 * dpr, 0, Math.PI * 2); ctx.fill(); }
      }
    };
    draw();
    window.addEventListener('resize', draw);
    return () => window.removeEventListener('resize', draw);
  }, [frame, state]);

  return (
    <div
      className={cn(
        'relative aspect-video w-full overflow-hidden rounded-[10px] bg-muted transition-shadow',
        state === 'signing' && 'shadow-[inset_0_0_0_4px_#FACC15]',
      )}
    >
      {frame && (
        <img ref={imgRef} src={`data:image/jpeg;base64,${frame.jpg}`} alt="Camera preview" className="absolute inset-0 size-full object-contain" />
      )}
      <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 size-full" />

      {(state === 'starting' || state === 'unavailable') && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-center text-xs text-muted-foreground">
          {state === 'starting' ? <LoaderCircle className="size-6 animate-spin" /> : <CameraOff className="size-6" />}
          {state === 'starting' ? 'Starting the camera…' : 'Camera not available. Close other apps using it, then restart Unmute.'}
        </div>
      )}

      <span className={cn('absolute top-3 left-3 flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium', badge.className)}>
        <BadgeIcon className={cn('size-3.5', badge.spin && 'animate-spin')} />
        {badge.label}
        {state === 'signing' && <span className="ml-0.5 size-1.5 animate-pulse rounded-full bg-foreground" aria-hidden />}
      </span>
    </div>
  );
}
