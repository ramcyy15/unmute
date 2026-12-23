// shadcn/ui Switch: off = mid-grey track with a white knob (visible on white cards);
// on = yellow track with black outline.
import * as React from 'react';
import * as SwitchPrimitive from '@radix-ui/react-switch';
import { cn } from '@/lib/utils';

export function Switch({ className, ...props }: React.ComponentProps<typeof SwitchPrimitive.Root>) {
  return (
    <SwitchPrimitive.Root
      className={cn(
        'peer inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border border-[#A3A39E] bg-[#D4D4CF] p-0.5 transition-colors hover:bg-[#C7C7C1]',
        'data-[state=checked]:border-foreground data-[state=checked]:bg-primary data-[state=checked]:hover:bg-primary-hover',
        'disabled:cursor-not-allowed disabled:opacity-50',
        'focus-visible:outline-[1.5px] focus-visible:outline-offset-2 focus-visible:outline-ring',
        className,
      )}
      {...props}
    >
      <SwitchPrimitive.Thumb className="block size-3.5 rounded-full border border-[#A3A39E] bg-card shadow-[0_1px_2px_rgba(10,10,10,0.25)] transition-transform data-[state=checked]:translate-x-4 data-[state=checked]:border-foreground" />
    </SwitchPrimitive.Root>
  );
}
