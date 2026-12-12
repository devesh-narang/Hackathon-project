import * as React from "react"
import { cn } from "cn"

function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "flex field-sizing-content min-h-16 w-full rounded-[4px] border border-[#1c2a2d] bg-[#0a1012] px-3 py-2.5 text-base text-[#e6f2ef] shadow-none transition-colors outline-none placeholder:text-[#7a948f] hover:border-[#2af5c8] focus-visible:border-[#2af5c8] focus-visible:ring-2 focus-visible:ring-[#2af5c8]/40 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-2 aria-invalid:ring-destructive/30 md:text-sm",
        className
      )}
      {...props}
    />
  )
}

export { Textarea }
