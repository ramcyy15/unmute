import { AudioLines, Brain, Captions, Headphones, LoaderCircle, PictureInPicture2, Play, Video, VolumeX } from 'lucide-react';
import type { Backend, Settings as SettingsT } from '@/hooks/useBackend';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Slider } from '@/components/ui/slider';
import { Switch } from '@/components/ui/switch';

// Output select values are strings: "auto", "default" (system speakers) or a device number.
const outputToUi = (v: SettingsT['output']) => (v === 'auto' ? 'auto' : v === null ? 'default' : String(v));
const outputFromUi = (v: string): SettingsT['output'] => (v === 'auto' ? 'auto' : v === 'default' ? null : Number(v));

export function Settings({ backend }: { backend: Backend }) {
  const { settings, status, models, voices, outputs, setSetting, previewVoice } = backend;

  return (
    <div className="flex flex-col gap-5">
      <header>
        <h1 className="text-xl font-semibold tracking-[-0.01em]">Settings</h1>
        <p className="mt-0.5 text-xs text-muted-foreground">Changes apply right away and are saved.</p>
      </header>

      {!settings ? (
        <p className="flex items-center gap-2 text-xs text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />Waiting for the backend…</p>
      ) : (
        <div className="grid max-w-[920px] gap-4 min-[900px]:grid-cols-2">
          <Card>
            <CardHeader>
              <div>
                <CardTitle><Brain />Recognition</CardTitle>
                <CardDescription>Which model reads your signs, and how sure it must be.</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-5">
              <Field label="Sign model" hint="71 signs is tuned for conversation. All 250 knows more signs but confuses them more often. Switching takes a few seconds.">
                <Select value={settings.model} onValueChange={(v) => setSetting('model', v)}>
                  <SelectTrigger aria-label="Sign model"><SelectValue /></SelectTrigger>
                  <SelectContent>{models.map((m) => <SelectItem key={m.id} value={m.id}>{m.name}</SelectItem>)}</SelectContent>
                </Select>
              </Field>
              <Field label="Confidence needed" value={`${Math.round(settings.threshold * 100)}%`} hint="Higher means fewer wrong signs, but some signs get missed.">
                <Slider min={0.3} max={0.95} step={0.05} value={[settings.threshold]} aria-label="Confidence needed"
                        onValueChange={([v]) => setSetting('threshold', v)} />
              </Field>
              <Field label="Pause that ends a sentence" value={`${settings.pause.toFixed(1)} s`}>
                <Slider min={0.5} max={2.5} step={0.1} value={[settings.pause]} aria-label="Pause that ends a sentence"
                        onValueChange={([v]) => setSetting('pause', v)} />
              </Field>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle><AudioLines />Voice and output</CardTitle>
                <CardDescription>How you sound, and where the voice goes.</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-5">
              <Field label="Voice">
                <div className="flex gap-2">
                  <Select value={settings.voice} onValueChange={(v) => setSetting('voice', v)}>
                    <SelectTrigger aria-label="Voice"><SelectValue /></SelectTrigger>
                    <SelectContent>{voices.map((v) => <SelectItem key={v.id} value={v.id}>{v.name}</SelectItem>)}</SelectContent>
                  </Select>
                  <Button variant="outline" onClick={previewVoice}><Play />Play</Button>
                </div>
              </Field>
              <Field label="Output (what the call hears)" hint='With VB-CABLE installed, pick "CABLE Input" here and "CABLE Output" as the mic in Zoom or Discord.'>
                <Select value={outputToUi(settings.output)} onValueChange={(v) => setSetting('output', outputFromUi(v))}>
                  <SelectTrigger aria-label="Output device"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="auto">Automatic (VB-CABLE if installed)</SelectItem>
                    {outputs.map((o) => <SelectItem key={String(o.id)} value={o.id === null ? 'default' : String(o.id)}>{o.name}</SelectItem>)}
                  </SelectContent>
                </Select>
              </Field>
              <Toggle icon={Headphones} label="Hear myself" hint="Also play the voice on my speakers." checked={settings.monitor} onChange={(v) => setSetting('monitor', v)} />
              <Toggle icon={VolumeX} label="Mute voice" hint="Show the sentence as text only." checked={settings.muted} onChange={(v) => setSetting('muted', v)} />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle><Video />During calls</CardTitle>
                <CardDescription>Your webcam works in one app at a time, so Unmute shares it with the call.</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-5">
              <Toggle icon={Video} label="Unmute camera" checked={settings.vcam} onChange={(v) => setSetting('vcam', v)}
                      hint={settings.vcam
                        ? status?.vcam ? `On. In Meet, Zoom or Discord choose "${status.vcam}" as your camera.` : status?.vcam_error ? `Not available: ${status.vcam_error}` : 'Starting…'
                        : 'Off. The call cannot use your webcam while Unmute is open.'} />
              <Toggle icon={PictureInPicture2} label="Mini view" hint="While you are in the call, a small window on top shows your signs and what Unmute said, so you don't need to switch back." checked={settings.overlay} onChange={(v) => setSetting('overlay', v)} />
              <Toggle icon={Captions} label="Captions on my video" hint="Show what Unmute said at the bottom of your video for a few seconds." checked={settings.captions} onChange={(v) => setSetting('captions', v)} />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

function Field({ label, value, hint, children }: { label: string; value?: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between text-[13px] font-medium">
        {label}
        {value && <span className="text-xs font-normal text-muted-foreground tabular-nums">{value}</span>}
      </div>
      {children}
      {hint && <p className="text-[11px] leading-snug text-muted-foreground">{hint}</p>}
    </div>
  );
}

function Toggle({ icon: Icon, label, hint, checked, onChange }: {
  icon: typeof Play; label: string; hint: string; checked: boolean; onChange: (v: boolean) => void;
}) {
  const id = `toggle-${label.replace(/\s+/g, '-').toLowerCase()}`;
  return (
    <div className="flex items-center gap-3">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-md border bg-muted"><Icon className="size-4" /></span>
      <label htmlFor={id} className="flex-1 cursor-pointer">
        <div className="text-[13px] font-medium">{label}</div>
        <div className="text-[11px] text-muted-foreground">{hint}</div>
      </label>
      <Switch id={id} checked={checked} onCheckedChange={onChange} />
    </div>
  );
}
