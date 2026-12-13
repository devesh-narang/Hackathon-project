// The "Hinglish KYC ticket" demo sample (shared/examples/samples.json): the demo opens with it.
// Synthetic: the Aadhaar is made up but passes the Verhoeff checksum, and the PAN follows the
// real PAN pattern.
export const HINGLISH_SAMPLE_TEXT =
  'Sir mera aadhaar 2341 2341 2346 se KYC fail ho gaya. PAN ABCPE1234F hai, refund rahul.s@okaxis pe bhej do. - Rahul Sharma'

// What the engine returns for that text with the rules + AI model (shield.engine.redact, preset
// ai_prompt; the name is the one the fine-tuned model found for this sample in
// data/compare_precomputed.json). Shown before the first live run, so the page needs no request.
export const SAMPLE_COPY =
  'Sir mera aadhaar [AADHAAR_1] se KYC fail ho gaya. PAN [PAN_1] hai, refund [UPI_1] pe bhej do. - [NAME_1]'
