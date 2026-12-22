// shadcn/ui Switch: yellow track with black outline when on.
import * as React from 'react';
import * as SwitchPrimitive from '@radix-ui/react-switch';
import { cn } from '@/lib/utils';

export function Switch({ className, ...props }: React.ComponentProps<typeof SwitchPrimitive.Root>) {
  return (
    <SwitchPrimitive.Root
      className={cn(
        'peer inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border bg-muted p-0.5 transition-colors',
        'data-[state=checked]:border-foreground data-[state=checked]:bg-primary',
        'focus-visible:outline-[1.5px] focus-visible:outline-offset-2 focus-visible:outline-ring',
        className,
      )}
      {...props}
    >
      <SwitchPrimitive.Thumb className="block size-3.5 rounded-full border bg-card transition-transform data-[state=checked]:translate-x-4 data-[state=checked]:border-foreground" />
    </SwitchPrimitive.Root>
  );
}
