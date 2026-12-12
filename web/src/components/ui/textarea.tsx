import * as React from "react"
import { cn } from "cn"

function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "flex field-sizing-content min-h-16 w-full rounded-xl border border-slate-200/90 bg-white/70 px-3 py-2.5 text-base text-slate-900 shadow-xs transition-all duration-200 outline-none placeholder:text-slate-400 hover:border-slate-300 focus-visible:border-emerald-500/70 focus-visible:bg-white focus-visible:ring-4 focus-visible:ring-emerald-500/15 disabled:cursor-not-allowed disabled:bg-input/50 disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-4 aria-invalid:ring-destructive/15 md:text-sm dark:border-slate-800 dark:bg-zinc-900/50 dark:text-slate-100 dark:hover:border-slate-700 dark:focus-visible:bg-zinc-900 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/30",
        className
      )}
      {...props}
    />
  )
}

export { Textarea }
