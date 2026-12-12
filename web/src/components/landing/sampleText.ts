// The "Hinglish KYC ticket" demo sample (shared/examples/samples.json). The masthead shows its
// copy for each purpose; the playground opens with it and makes the copy live on load.
// Synthetic: the Aadhaar is made up but passes the Verhoeff checksum, and the PAN follows the
// real PAN pattern.
export const HINGLISH_SAMPLE_TEXT =
  'Sir mera aadhaar 2341 2341 2346 se KYC fail ho gaya. PAN ABCPE1234F hai, refund rahul.s@okaxis pe bhej do. - Rahul Sharma'

// What the engine returns for that text with each preset (shield.engine.redact; the name is the
// one the fine-tuned model found for this sample in data/compare_precomputed.json). The log-file
// tags are 4 characters of a keyed hash, so a server with its own key prints different ones.
export const SAMPLE_COPIES = {
  ai_prompt:
    'Sir mera aadhaar [AADHAAR_1] se KYC fail ho gaya. PAN [PAN_1] hai, refund [UPI_1] pe bhej do. - [NAME_1]',
  support_screen:
    'Sir mera aadhaar XXXX XXXX 2346 se KYC fail ho gaya. PAN [PAN] hai, refund [UPI] pe bhej do. - [NAME]',
  log_file:
    'Sir mera aadhaar [AADHAAR:19d8] se KYC fail ho gaya. PAN [PAN:f5fc] hai, refund [UPI:de60] pe bhej do. - [NAME:105e]',
} as const
