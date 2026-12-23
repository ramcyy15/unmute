import { useEffect, useState } from 'react';
import { RotateCcw, TriangleAlert } from 'lucide-react';
import { useBackend } from '@/hooks/useBackend';
import { Sidebar, type View } from '@/components/Sidebar';
import {
  AlertDialog, AlertDialogAction, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { Welcome } from '@/screens/Welcome';
import { Live } from '@/screens/Live';
import { Guide } from '@/screens/Guide';
import { Settings } from '@/screens/Settings';
import { Tutorial } from '@/screens/Tutorial';

const TUTORIAL_KEY = 'unmute.tutorialDone';

export default function App() {
  const backend = useBackend();
  const [started, setStarted] = useState(false);
  const [touring, setTouring] = useState(false);
  const [view, setView] = useState<View>('live');
  const ready = backend.connection === 'connected';
  const overlayOn = started && !touring && backend.settings?.overlay !== false;

  // The floating mini view only makes sense once the main screens are open.
  useEffect(() => { window.unmute?.setOverlay(overlayOn); }, [overlayOn]);

  const start = () => {
    setStarted(true);
    setTouring(localStorage.getItem(TUTORIAL_KEY) !== '1'); // first launch: show the quick tutorial
  };
  const endTour = () => {
    localStorage.setItem(TUTORIAL_KEY, '1');
    setTouring(false);
    setView('live');
  };

  if (!started) return <Welcome backendReady={ready} onStart={start} />;
  if (touring) return <Tutorial backend={backend} onDone={endTour} />;

  return (
    <div className="flex h-full animate-fade-in max-[900px]:flex-col">
      <Sidebar view={view} onView={setView} backend={backend} />
      <main className="min-w-0 flex-1 overflow-y-auto p-6 max-[900px]:p-4">
        {view === 'live' && <Live backend={backend} />}
        {view === 'guide' && <Guide backend={backend} onTutorial={() => setTouring(true)} />}
        {view === 'settings' && <Settings backend={backend} />}
      </main>

      <AlertDialog open={backend.connection === 'stopped'}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle><TriangleAlert className="text-destructive" />Unmute's backend stopped</AlertDialogTitle>
            <AlertDialogDescription>
              The part of Unmute that runs the camera and the sign model closed
              {backend.exitCode !== null ? ` (code ${backend.exitCode})` : ''}. Restart it to keep signing.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogAction onClick={backend.restart}><RotateCcw />Restart</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
