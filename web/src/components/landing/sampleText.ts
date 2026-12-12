export const HINGLISH_SAMPLE_PARTS = [
  { text: 'mera Aadhaar ' },
  { text: '2341 2341 2346', token: '<AADHAAR_1>', label: 'Aadhaar' },
  { text: ' hai, PAN ' },
  { text: 'ABCDE1234F', token: '<PAN_1>', label: 'PAN' },
  { text: ', refund ' },
  { text: 'rahul.k@okaxis', token: '<UPI_1>', label: 'UPI ID' },
  { text: ' pe bhejo' },
] as const

export const HINGLISH_SAMPLE_TEXT = HINGLISH_SAMPLE_PARTS
  .map(({ text }) => text)
  .join('')
