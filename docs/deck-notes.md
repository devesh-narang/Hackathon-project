# Deck notes (10 slides, official template)

Template: https://rackitup.karmaenterprises.tech/RackItUp-2026-PPT-Template.pptx. One idea per
slide, big text, real screenshots from `docs/screenshots/`.

Every number below comes from `data/results.json` (written by `ml/eval.py`, 12 Dec) or from the
README, which reads the same file. Do not round differently on the slides. Claims from
outside sources carry the date they were checked and a link.

Naming: the project, the site and the repo are all **obscura-india**.

---

## 1. Title

**On the slide:** obscura-india: send the AI a locker number, not the Aadhaar.
Covers Indian personal data in text before it reaches a log file or an AI tool, and puts it
back afterwards. Devesh Narang · Tanishq · Rack It Up 2026, Developer Tools & Infra.

**Visual:** a fresh screenshot of the live site's first screen (headline and demo).

**Say:** At a bank, your papers stay in the locker and you carry only the locker number. Text
has no such habit: support teams paste the whole Aadhaar into AI tools. obscura-india gives text
that habit.

## 2. The problem

**On the slide:** Personal data leaks from copies: logs, support screens, vendor files, AI
prompts. And Indian support tickets look like this:
`Sir mera aadhaar 2341 2341 2346 se KYC fail ho gaya. PAN ABCPE1234F hai, refund rahul.s@okaxis pe bhej do.`

**Say:** Hinglish, Devanagari, IDs next to order numbers. That is the kind of text that gets
pasted into AI tools.

- Checked on 13 Dec: the DPDP Act, 2023 allows a penalty of **up to ₹250 crore** for failing to
  take reasonable security safeguards against a personal data breach (section 8(5); the amount
  is in the Schedule to the Act). Say "up to": the Data Protection Board sets the actual amount.
- Checked on 13 Dec, all three were reported in the press; say "reported", name no individuals,
  and never say "DPDP compliant":
  - Jan 2019: an SBI SMS server (SBI Quick) was left without a password, exposing phone numbers,
    balances and recent transactions of millions of customers. SBI later denied a breach.
    TechCrunch, 30 Jan 2019: https://techcrunch.com/2019/01/30/state-bank-india-data-leak/
  - Aug 2025: staff at a Gurugram call centre allegedly leaked SBI Card customer data; Delhi Police
    arrested 18 people over about ₹2.6 crore of fraud. The Tribune:
    https://www.tribuneindia.com/news/haryana/data-leak-from-gurugram-call-centre-leads-to-rs-2-60-cr-credit-card-fraud-18-nabbed
  - Oct 2026: SBI told the stock exchanges that 3,897 customer records (names, mobile numbers,
    dates of birth, addresses) had turned up on the dark web. Moneylife:
    https://www.moneylife.in/article/sbi-data-leak-3897-customer-records-found-in-preliminary-analysis-iff-says-customers-not-informed/81988.html

## 3. The idea

**On the slide:** The real value stays in the locker; the text carries a locker number:
`[AADHAAR_1]`, `[PAN_1]`, `[NAME_1]`. The AI's reply is opened again with your key.
(The API also offers `XXXX XXXX 2346` for support screens and `[AADHAAR:19d8]` for logs.)

**Visual:** the demo after *Cover it*, with the teal locker plates.

**Say:** The same value always gets the same locker number, so the AI's answer can be filled
back in. The real values never go to the AI.

## 4. Why existing tools fall short

**On the slide (numbers from our test set):**

| | Names left visible | Look-alike numbers covered by mistake |
|---|---|---|
| obscura-india | 6.3% | 4.0% |
| OpenAI privacy filter | 15.8% | 88.3% |
| Microsoft Presidio | 39.0% | 54.9% |
| indic-pii | 37.9% | 48.1% |

**Say, and keep it fair:** Presidio and indic-pii catch neatly written IDs well (Aadhaar left
visible: Presidio 4.2%, indic-pii 1.4%). Where they struggle on our test set (English, Hinglish
and Devanagari) is names, and telling an Aadhaar from a 12-digit order number. This is our
synthetic Indian test set, our use case, not theirs.

## 5. Demo

**Visual:** a fresh screenshot of the demo with the "Order ID that looks like an Aadhaar"
sample covered (take it with the model warm, see `docs/video-script.md`).

**Say:** The order number stays; the Aadhaar is covered. Presidio and indic-pii cover both;
OpenAI's privacy filter calls the order number an account and the Aadhaar a phone number.

## 6. How it works

**On the slide (a left-to-right strip):** rules and checksums (Verhoeff, Luhn, PAN pattern,
context words) → Qwen3.5-2B + LoRA lists what it found as JSON → exact-match check (drop
anything not in the text verbatim or failing its checksum) → placeholders and a 30-minute
in-memory vault → restore.

**Say:** The model never rewrites the text, so it cannot damage it: 99.4% of the other text
stays intact. If the model is slow (over 8 s) or asleep, the rules answer alone and the page
says so.

## 7. The Adaption pipeline

**On the slide:** Invent (templates) → local synthetic filling with checksum-valid fake IDs →
raw upload → AutoScientist LoRA on Qwen3.5-2B → our own held-out test.
The model alone, same prompt: **100% → 6.5%** of personal data left visible after training.

**Say:** We also trained a bigger v2 on 35,176 rows; on the frozen test set it did worse
(4.3% left visible, 13.6% of decoys covered, against v1's 2.9% and 6.5% on the same day; v1 re-run on 16 Dec with the current rules: 2.4% and 4.0%), so v1 stays live.
470 of 1,250 Adaption credits used; every charge is in `ml/credit_log.md`.

## 8. Results

**On the slide:** a screenshot of the two charts on the live site, or this table:

| Tool | Left visible ↓ | Look-alikes covered ↓ | Text intact ↑ | Time per text |
|---|---|---|---|---|
| **obscura-india (rules + model)** | **2.4%** | **4.0%** | **99.4%** | 3.0 s |
| obscura-india, rules only | 38.3% | 2.5% | 99.6% | <1 ms |
| OpenAI privacy filter | 12.0% | 88.3% | 80.9% | 231 ms |
| Microsoft Presidio | 33.8% | 54.9% | 80.2% | 9 ms |
| indic-pii | 38.7% | 48.1% | 78.6% | 5 ms |

300 synthetic texts kept out of training: 698 planted values, 324 look-alike numbers. Time is
the median per text on an L4 GPU, including the HTTP call. Our two rows were re-run on 16 Dec; the
three other tools were measured on 12 Dec.

**One honest line:** names are still the hardest (6.3% left visible), and texts mixing
Devanagari and Latin script are the weakest slice (8.6% left visible).

## 9. Works where the text already goes

**On the slide:** Web playground · OpenAI-compatible gateway (change one `base_url`) · Windows
tray app: `Ctrl+Alt+M` covers the selected text, `Ctrl+Alt+R` puts the values back, a
clipboard guard warns, runs offline · Python package `shield`.

**Say:** The gateway masks with the rules today (IDs, phones, emails, UPI, accounts), not yet
names and addresses.

## 10. Limits, next steps, links

**On the slide:** Text only (no images or PDFs) · synthetic test set · names hardest · free GPU
hosting sleeps (about 25 s to wake).
Next: more Indian languages, numbers written in words, the model inside the gateway, a pip
package.
Links: https://obscura-india.onrender.com · github.com/devesh-narang/obscura-india ·
huggingface.co/swaggerlatino/obscura-india-qwen3.5-2b-lora-v1 ·
huggingface.co/datasets/swaggerlatino/hinglish-pii-benchmark

---

## Questions to prepare (from the pitch plan)

- **Why not regex?** Rules alone leave 38.3% visible: no names, addresses or dates of birth.
- **Why not GPT?** You would be sending the original to a third party, which is the problem.
- **False positives?** 4.0% of look-alike numbers are covered by mistake; 2.5% with the rules alone.
- **Any real data?** No. Every ID is synthetic and checksum-valid; the test set is generated.
- **Licences?** Code Apache 2.0; model and datasets on Hugging Face.
- **How would a company deploy it?** The Docker image (API and page) or the gateway in front of
  their AI client; the engine is a plain Python package.
- **What if the model is wrong?** It only lists items; the exact-match check drops anything not
  in the text, and the rules still run.
