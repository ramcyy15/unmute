// shadcn/ui Hover Card: quick, non-blocking details (hotkey hints, sign notes, device info).
import * as React from 'react';
import * as HoverCardPrimitive from '@radix-ui/react-hover-card';
import { cn } from '@/lib/utils';

export const HoverCard = (props: React.ComponentProps<typeof HoverCardPrimitive.Root>) => (
  <HoverCardPrimitive.Root openDelay={200} closeDelay={100} {...props} />
);
export const HoverCardTrigger = HoverCardPrimitive.Trigger;

export function HoverCardContent({ className, sideOffset = 6, ...props }: React.ComponentProps<typeof HoverCardPrimitive.Content>) {
  return (
    <HoverCardPrimitive.Portal>
      <HoverCardPrimitive.Content
        sideOffset={sideOffset}
        className={cn('z-50 w-64 rounded-lg border bg-card p-3 text-xs leading-relaxed shadow-float animate-fade-in', className)}
        {...props}
      />
    </HoverCardPrimitive.Portal>
  );
}
