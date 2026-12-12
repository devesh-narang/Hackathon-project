export function FeatureStripSection() {
  return (
    <section id="how-it-works" className="pt-12 sm:py-16">
      <div className="wrap">
        <h2 className="mb-6 font-mono text-sm uppercase tracking-wider text-muted">HOW IT WORKS</h2>
        <div className="prose prose-sm max-w-none text-muted">
          <ol className="list-decimal list-inside space-y-4">
            <li>
              <p className="font-mono text-sm uppercase tracking-wider text-muted">Rules and checksums</p>
              <p>Validate structured IDs before masking. Distinguish a valid Aadhaar from an order number using Verhoeff and Luhn checksums. Fixed-format IDs like Aadhaar, PAN, UPI, phone, account and card numbers are caught by regex plus checksum validators.</p>
            </li>
            <li>
              <p className="font-mono text-sm uppercase tracking-wider text-muted">Fine-tuned model</p>
              <p>Find names and addresses in English, Hinglish and Devanagari. A small fine-tuned model (Qwen3.5-2B with LoRA adapter) handles context that fixed patterns miss.</p>
            </li>
            <li>
              <p className="font-mono text-sm uppercase tracking-wider text-muted">Reversible tokens</p>
              <p>Swap matches for placeholders like <span className="font-stamp text-tape-text font-semibold">[PAN_1]</span>. The same real value always gets the same placeholder within one vault. Tokens can be restored when needed.</p>
            </li>
            <li>
              <p className="font-mono text-sm uppercase tracking-wider text-muted">Order ID safe</p>
              <p>Leave 12-digit order IDs alone. Tokens like 482913746582 in the next line are never covered — they pass through unmasked.</p>
            </li>
          </ol>
        </div>
      </div>
    </section>
  )
}