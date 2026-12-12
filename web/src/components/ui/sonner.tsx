import { Toaster as Sonner, type ToasterProps } from "sonner"
import { CircleCheckIcon, InfoIcon, TriangleAlertIcon, OctagonXIcon, Loader2Icon } from "lucide-react"

const Toaster = ({ ...props }: ToasterProps) => {
  return (
    <Sonner
      theme="dark"
      position="bottom-right"
      className="toaster group"
      icons={{
        success: (
          <CircleCheckIcon className="size-4 text-muted" />
        ),
        info: (
          <InfoIcon className="size-4 text-muted" />
        ),
        warning: (
          <TriangleAlertIcon className="size-4 text-muted" />
        ),
        error: (
          <OctagonXIcon className="size-4 text-tape-text" />
        ),
        loading: (
          <Loader2Icon className="size-4 animate-spin" />
        ),
      }}
      style={
        {
          "--normal-bg": "var(--dossier)",
          "--normal-text": "var(--text)",
          "--normal-border": "var(--border)",
          "--border-radius": "4px",
        } as React.CSSProperties
      }
      toastOptions={{
        classNames: {
          toast:
            "cn-toast border border-border rounded-[4px] px-4 py-3 text-sm font-medium",
        },
      }}
      {...props}
    />
  )
}

export { Toaster }
