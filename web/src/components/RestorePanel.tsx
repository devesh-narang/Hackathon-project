import { useState } from 'react'
import { Loader2, Undo2 } from 'lucide-react'

import { ApiRequestError, restoreText } from '@/api'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'

interface RestorePanelProps {
  vaultId: string
  maskedText: string
}

/**
 * Step 2 of the round trip: paste what the AI answered (it uses the same [TYPE_N] placeholders)
 * and get the real values back from the vault. The real values are shown only here, in the
 * restored output the user asked for (AGENTS.md section 7).
 */
export function RestorePanel({ vaultId, maskedText }: RestorePanelProps) {
  // A plausible AI reply that reuses the placeholders, so the demo works with one click.
  const placeholders = Array.from(new Set(maskedText.match(/\[[A-Z]+_\d+\]/g) ?? []))
  const example = placeholders.length
    ? `Done. I have noted ${placeholders.join(', ')} and will follow up on this ticket.`
    : maskedText
  const [reply, setReply] = useState(example)
  const [restored, setRestored] = useState<string | null>(null)
  const [replaced, setReplaced] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function handleRestore() {
    setBusy(true)
    setError(null)
    try {
      const res = await restoreText({ text: reply, vault_id: vaultId })
      if (res.isMock) {
        setError('The server is not reachable right now, so nothing was restored.')
        setRestored(null)
        return
      }
      setRestored(res.data.restored_text)
      setReplaced(res.data.replaced)
    } catch (err) {
      setRestored(null)
      if (err instanceof ApiRequestError && err.code === 'vault_not_found') {
        setError('This vault has expired (vaults live 30 minutes in memory). Shield the text again.')
      } else {
        setError('Could not restore right now. Please try again.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-3 border-t border-border pt-4">
      <div className="space-y-1">
        <h3 className="font-display text-lg font-bold text-ink">
          Restore the real values
        </h3>
        <p className="font-mono text-xs leading-relaxed text-muted">
          Send the masked text to any AI tool, paste its reply here, and the placeholders turn back
          into the real values. They were never sent anywhere; they stay in this server&apos;s
          memory for 30 minutes.
        </p>
      </div>
      <Textarea
        value={reply}
        onChange={(e) => setReply(e.target.value)}
        rows={3}
        aria-label="AI reply containing placeholders"
        className="rounded-[4px] border border-border bg-page p-3 font-mono text-sm leading-relaxed text-ink focus-visible:border-stamp focus-visible:ring-stamp/40"
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void handleRestore()}
          disabled={busy || !reply.trim()}
          className="h-8 rounded-[4px] border-stamp/40 bg-page font-mono text-xs text-stamp hover:bg-stamp/10"
        >
          {busy ? <Loader2 className="size-4 animate-spin" /> : <Undo2 className="size-4" />}
          RESTORE
        </Button>
        {restored !== null && (
          <span className="font-mono text-xs text-muted">
            {replaced} {replaced === 1 ? 'placeholder' : 'placeholders'} restored
          </span>
        )}
      </div>
      {error && (
        <p role="alert" className="font-mono text-xs font-medium text-rose-400">
          {error}
        </p>
      )}
      {restored !== null && (
        <div
          aria-label="Restored text"
          className="rounded-[4px] border border-stamp/40 bg-stamp/[0.06] p-4 font-mono text-sm leading-relaxed whitespace-pre-wrap break-words text-ink"
        >
          {restored}
        </div>
      )}
    </div>
  )
}
