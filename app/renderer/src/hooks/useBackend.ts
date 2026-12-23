// Connection to the Python backend (backend/scripts/server.py) over ws://127.0.0.1:<port>.
import { useCallback, useEffect, useRef, useState } from 'react';

export type Option = { id: string; name: string };
export type OutputOption = { id: number | null; name: string };
export type Settings = {
  model: string;
  voice: string;
  output: 'auto' | number | null;
  monitor: boolean;
  muted: boolean;
  threshold: number;
  pause: number;
  vcam: boolean;
  captions: boolean;
  overlay: boolean;
};
export type Status = {
  camera: boolean;
  active: boolean;
  hands: boolean;
  fps: number;
  top: string;
  prob: number;
  glosses: string[];
  muted: boolean;
  output: string;
  model: string;
  vcam: string | null;
  vcam_error: string | null;
};
export type Frame = { jpg: string; hands: [number, number][][] };
export type Sentence = {
  id: number;
  at: Date;
  glosses: string[];
  sentence: string;
  wait_ms: number | null;
  sentence_source: string;
  muted: boolean;
};
export type GuideSign = { id: string; label: string; note: string | null; video: string | null };
export type GuidePhrase = { signs: string[]; labels: string[] };
export type Guide = { model: string; signs: GuideSign[]; phrases: GuidePhrase[] };
export type TutorialStep = {
  icon: string; title: string; body: string; body_speaker?: string; body_novcam?: string;
  goal: 'hands' | 'signing' | 'gloss' | 'sentence' | 'vcam' | 'cable' | 'setup' | null; sign?: string;
  points?: { icon: string; text: string }[];
};
export type SetupItem = { id: string; name: string; need: 'required' | 'recommended'; why: string; url: string | null; ok: boolean };
export type HistoryPoint = { t: number; confidence: number };
export type Connection = 'starting' | 'connecting' | 'connected' | 'stopped';

const STORE_KEY = 'unmute.settings';
const SAVED_KEYS: (keyof Settings)[] = ['model', 'voice', 'output', 'monitor', 'muted', 'threshold', 'pause', 'vcam', 'captions', 'overlay'];
const HISTORY_SECONDS = 15;

export function useBackend() {
  const [connection, setConnection] = useState<Connection>('starting');
  const [models, setModels] = useState<Option[]>([]);
  const [voices, setVoices] = useState<Option[]>([]);
  const [outputs, setOutputs] = useState<OutputOption[]>([]);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [frame, setFrame] = useState<Frame | null>(null);
  const [sentences, setSentences] = useState<Sentence[]>([]);
  const [history, setHistory] = useState<HistoryPoint[]>([]);
  const [guide, setGuide] = useState<Guide | null>(null);
  const [tutorial, setTutorial] = useState<TutorialStep[]>([]);
  const [setup, setSetup] = useState<SetupItem[]>([]);
  const [hotkey, setHotkey] = useState('Ctrl+Shift+Space');
  const [exitCode, setExitCode] = useState<number | null>(null);

  const ws = useRef<WebSocket | null>(null);
  const port = useRef(8765);
  const retry = useRef<number | undefined>(undefined);
  const appliedSaved = useRef(false);
  const nextId = useRef(1);

  const send = useCallback((msg: object) => {
    if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(msg));
  }, []);

  const setSetting = useCallback(
    <K extends keyof Settings>(key: K, value: Settings[K]) => {
      setSettings((s) => (s ? { ...s, [key]: value } : s));
      const saved = JSON.parse(localStorage.getItem(STORE_KEY) || '{}');
      saved[key] = value;
      localStorage.setItem(STORE_KEY, JSON.stringify(saved));
      send({ cmd: 'set', key, value });
    },
    [send],
  );

  const connect = useCallback(() => {
    window.clearTimeout(retry.current);
    ws.current?.close();
    setConnection('connecting');
    const socket = new WebSocket(`ws://127.0.0.1:${port.current}`);
    ws.current = socket;
    socket.onopen = () => setConnection('connected');
    socket.onclose = () => {
      if (ws.current !== socket) return;
      setConnection((c) => (c === 'stopped' ? c : 'connecting'));
      retry.current = window.setTimeout(connect, 1000);
    };
    socket.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      switch (msg.type) {
        case 'hello': {
          setModels(msg.models);
          setVoices(msg.voices);
          setOutputs(msg.outputs);
          setSettings(msg.settings);
          setTutorial(msg.tutorial ?? []);
          if (!appliedSaved.current) {
            // Re-apply what the user chose last time (the backend starts with defaults).
            appliedSaved.current = true;
            const saved = JSON.parse(localStorage.getItem(STORE_KEY) || '{}');
            for (const key of SAVED_KEYS) {
              if (key === 'model' && !msg.models.some((m: { id: string }) => m.id === saved.model)) continue;
              if (key in saved && JSON.stringify(saved[key]) !== JSON.stringify(msg.settings[key])) {
                socket.send(JSON.stringify({ cmd: 'set', key, value: saved[key] }));
              }
            }
          }
          break;
        }
        case 'settings':
          setSettings(msg.settings);
          break;
        case 'setup':
          setSetup(msg.items);
          break;
        case 'guide':
          setGuide({ model: msg.model, signs: msg.signs, phrases: msg.phrases });
          break;
        case 'status':
          if (msg.camera === false) {
            setStatus((s) => (s ? { ...s, camera: false } : null));
            setFrame(null);
            break;
          }
          setStatus(msg);
          setHistory((h) => {
            const t = performance.now() / 1000;
            const point = { t, confidence: msg.active && msg.top !== 'none' ? msg.prob : 0 };
            return [...h.filter((p) => t - p.t < HISTORY_SECONDS), point];
          });
          break;
        case 'frame':
          setFrame({ jpg: msg.jpg, hands: msg.hands });
          break;
        case 'sentence':
          setSentences((list) => [{ ...msg, id: nextId.current++, at: new Date() }, ...list].slice(0, 100));
          break;
        case 'error':
          console.warn('backend:', msg.message);
          break;
      }
    };
  }, []);

  useEffect(() => {
    const bridge = window.unmute;
    if (!bridge) return;
    bridge.info().then((info) => {
      port.current = info.port;
      setHotkey(info.hotkey.replace('CommandOrControl', 'Ctrl'));
      if (info.ready) connect();
    });
    const offs = [
      bridge.onBackendReady((info) => {
        port.current = info.port;
        setExitCode(null);
        connect();
      }),
      bridge.onBackendExit(({ code }) => {
        setConnection('stopped');
        setExitCode(code);
        setStatus(null);
        setFrame(null);
        window.clearTimeout(retry.current);
        const old = ws.current;
        ws.current = null;
        old?.close();
      }),
      bridge.onHotkey(() => send({ cmd: 'toggle' })),
    ];
    return () => {
      offs.forEach((off) => off());
      window.clearTimeout(retry.current);
      const old = ws.current;
      ws.current = null;
      old?.close();
    };
  }, [connect, send]);

  const restart = useCallback(() => {
    setConnection('starting');
    setExitCode(null);
    window.unmute?.restartBackend();
  }, []);

  return {
    connection, exitCode, models, voices, outputs, settings, status, frame, sentences, history, guide, tutorial, setup, hotkey,
    send, setSetting, restart,
    toggle: () => send({ cmd: 'toggle' }),
    clearSigns: () => send({ cmd: 'clear' }),
    clearTranscript: () => setSentences([]),
    previewVoice: () => send({ cmd: 'preview_voice' }),
    checkSetup: () => send({ cmd: 'check_setup' }),
  };
}

export type Backend = ReturnType<typeof useBackend>;
