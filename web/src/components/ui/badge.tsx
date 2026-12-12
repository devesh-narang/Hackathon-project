import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"
import { Slot } from "radix-ui"

const badgeVariants = cva(
  "group/badge inline-flex min-h-6 w-fit shrink-0 items-center justify-center gap-1 overflow-hidden rounded-[2px] border border-transparent px-2 py-0.5 text-sm font-medium whitespace-nowrap transition-colors focus-visible:border-text focus-visible:ring-2 focus-visible:ring-border/60 has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 aria-invalid:border-tape-text aria-invalid:ring-tape-text/30 [&>svg]:pointer-events-none [&>svg]:size-3!",
  {
    variants: {
      variant: {
        default: "bg-tape text-paper [a]:hover:bg-tape/90",
        secondary:
          "bg-raised text-text [a]:hover:bg-border",
        destructive:
          "bg-tape/10 text-tape-text focus-visible:ring-tape-text/20 dark:bg-tape/20 dark:focus-visible:ring-tape-text/40 [a]:hover:bg-tape/20",
        outline:
          "border-border text-text [a]:hover:bg-raised [a]:hover:text-text",
        ghost:
          "text-muted hover:bg-raised hover:text-text",
        link: "text-text underline-offset-4 hover:underline",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

function Badge({
  className,
  variant = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "span"

  return (
    <Comp
      data-slot="badge"
      data-variant={variant}
      className={cn(badgeVariants({ variant }), className)}
      {...props}
    />
  )
}

export { Badge, badgeVariants }
