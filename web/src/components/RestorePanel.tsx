import { useState } from 'react'
import { Loader2 } from 'lucide-react'

import { ApiRequestError, restoreText } from '@/api'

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
        setError('These values have expired (they are kept in memory for 30 minutes). Make the copy again.')
      } else {
        setError('Could not put the values back right now. Please try again.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-labelledby="restore-title" className="mt-10 border-t border-rule pt-8">
      <div className="grid gap-x-10 gap-y-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <h3 id="restore-title" className="text-[22px]">
            When the answer comes back
          </h3>
          <p className="mt-2 max-w-[46ch] text-ink-2">
            Send the copy to any AI tool and paste its reply here. Each placeholder is swapped back
            for the real value. The values never left: they sit in this server&apos;s memory for 30
            minutes, then they are gone.
          </p>
        </div>

        <div>
          <label htmlFor="restore-reply" className="text-[14px] font-semibold text-ink-2">
            The AI&apos;s reply, with placeholders
          </label>
          <textarea
            id="restore-reply"
            value={reply}
            onChange={(e) => setReply(e.target.value)}
            rows={3}
            className="mt-1.5 block w-full resize-y rounded-[2px] border border-rule bg-paper px-4 py-3 text-[16px] leading-relaxed text-ink focus:border-pen focus:outline-none"
          />
          <div className="mt-3 flex flex-wrap items-center gap-4">
            <button
              type="button"
              className="btn-pen"
              onClick={() => void handleRestore()}
              disabled={busy || !reply.trim()}
            >
              {busy && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
              Put the real values back
            </button>
            {restored !== null && (
              <span className="text-[15px] text-ink-2">
                {replaced} {replaced === 1 ? 'value' : 'values'} put back
              </span>
            )}
          </div>
          {error && (
            <p role="alert" className="mt-3 text-[15px] font-medium text-alert">
              {error}
            </p>
          )}
          {restored !== null && (
            <div className="sheet mt-4" aria-label="The reply with the real values">
              <div className="sheet-label">
                <span>The reply, for your eyes only</span>
              </div>
              <p className="whitespace-pre-wrap break-words px-[18px] py-4 text-[17px] leading-[1.8]">
                {restored}
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
