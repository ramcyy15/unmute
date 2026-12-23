// The bridge exposed by src/preload.js.
type Unsubscribe = () => void;

interface UnmuteBridge {
  info(): Promise<{ port: number; hotkey: string; ready: boolean }>;
  restartBackend(): Promise<void>;
  openExternal(url: string): Promise<void>;
  setOverlay(enabled: boolean): Promise<void>;
  showMain(): Promise<void>;
  onBackendReady(cb: (info: { port: number }) => void): Unsubscribe;
  onBackendExit(cb: (info: { code: number | null }) => void): Unsubscribe;
  onBackendLog(cb: (text: string) => void): Unsubscribe;
  onHotkey(cb: () => void): Unsubscribe;
}

interface Window {
  unmute?: UnmuteBridge;
}
