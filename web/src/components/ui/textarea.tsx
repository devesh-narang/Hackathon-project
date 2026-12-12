import * as React from "react"
import { cn } from "cn"

function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "flex field-sizing-content min-h-16 w-full rounded-[4px] border border-border bg-page px-3 py-2.5 text-base text-ink shadow-none transition-colors outline-none placeholder:text-muted hover:border-ink-blue focus-visible:border-ink-blue focus-visible:ring-2 focus-visible:ring-ink-blue/20 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-2 aria-invalid:ring-destructive/30 md:text-base",
        className
      )}
      {...props}
    />
  )
}

export { Textarea }
