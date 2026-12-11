"""Templates for the FROZEN test set (data/test_heldout.jsonl).

Rules for this file
-------------------
* Training code must never import it (tests/test_heldout.py checks that). The point of a held-out
  set is that nothing in training has seen its wording.
* The wording here is deliberately unlike the planned training scenarios (KYC-failure tickets,
  refund disputes, bank SMS/OTP logs, call-centre notes, loan-collection notes, app/JSON logs,
  ChatGPT prompts): it covers other domains (insurance, gas, schools, courier, IRCTC, ITR, PF,
  hotels, cabs, ...) and other log formats (nginx, syslog, SQL, YAML, XML, HTTP dumps, ...).
* Values are filled from the "heldout" name partition, which shares no name with training.

Editing the 30 "handwritten" tickets
------------------------------------
Edit the strings below, then rebuild with `python -m ml.build_heldout --force`. Do not hand-edit the .jsonl:
its character offsets would go stale. Slots are documented in ml/fakes.py (SLOTS).
{SLOT#n} repeats one value; {AADHAAR_PLAIN}, {PHONE_PLAIN} and {CARD_PLAIN} give digits only.
"""

# --- 100 rows: Hinglish (Roman script Hindi + English) --------------------------------------
HINGLISH = [
    "{NAME} ji, aapka Aadhaar {AADHAAR} abhi tak bank account se link nahi hai. Branch aakar form bhar dijiye.",
    "bhai mera PAN {PAN} hai aur Aadhaar {AADHAAR}, dono link karwa do please. phone {PHONE} pe call karna",
    "Policy claim ke liye documents bhej raha hu - mera naam {NAME}, DOB {DOB}, claim no {INVOICE}, mobile {PHONE}. Hospital ka payment UTR {UTR} se hua tha.",
    "Gas cylinder booking fail ho gayi. Delivery wale ne bola OTP {OTP} bhej diya par app accept nahi kar raha. Booking id {ORDER_ID}. Delivery address: {ADDRESS}",
    "Dear sir, mera electricity bill 2 baar kat gaya. UPI {UPI} se pay kiya tha, txn {UTR}. Meter reading wale ka naam {NAME}. Please refund karo.",
    "School admission form: bachche ka naam {NAME}, papa ka phone {PHONE}, DOB {DOB}, ghar ka pata {ADDRESS}.",
    "Courier wala bol raha hai AWB {ORDER_ID} ka parcel {ADDRESS} pe nahi mila. Receiver {NAME}, contact {PHONE}.",
    "IRCTC refund pending hai. A/c {ACCOUNT} mein aana tha, txn ref {UTR}. - {NAME}",
    "Maine recharge kiya {PHONE} pe, 299 ka. Payment UPI {UPI} se hua, ref {UTR}. Recharge nahi aaya, order {ORDER_ID} dekho.",
    "Challan aaya hai mere naam pe - {NAME}. Gaadi mere paas hai hi nahi! Meri ID {AADHAAR} hai, notice {INVOICE} {EMAIL} pe mila.",
    "Mama ji ka PF withdraw karna hai. UAN {UAN}, Aadhaar {AADHAAR}, bank a/c {ACCOUNT}. Phone {PHONE}.",
    "Hi, main {FIRST_NAME} bol raha hu. mera card {CARD} kal se block hai, expiry {EXPIRY}. Please unblock kar do.",
    "Resume forward kar raha hu: {NAME}, {EMAIL}, {PHONE}. Current location {ADDRESS}. 3 saal ka experience hai.",
    "OTP aaya tha {OTP} lekin app accept nahi kar raha. Number {PHONE} hai mera. Order {ORDER_ID} cancel karna hai.",
    "ITR refund abhi tak nahi aaya. PAN {PAN}, bank {ACCOUNT}, acknowledgement {INVOICE}. Contact {EMAIL}",
    "Property registry ke liye seller {NAME} ka PAN {PAN} aur Aadhaar {AADHAAR} chahiye. Buyer {NAME} ka bhi.",
    "Doctor appointment confirm: patient {NAME}, DOB {DOB}, mobile {PHONE}. Reports {EMAIL} pe bhej denge. Bill {INVOICE}.",
    "arre yaar galti se group mein bhej diya - card {CARD}, Exp {EXPIRY}, CVV {CVV}. Please delete kar do sab log!",
    "Salary slip chahiye? Employee {NAME}, PAN {PAN}, a/c {ACCOUNT}. Slip no {INVOICE}.",
    "Hotel booking ke liye ID: Aadhaar {AADHAAR}. Guest {NAME}, {PHONE}. Booking {ORDER_ID}.",
    "Uber driver {NAME} ne OTP {OTP} manga aur phir {PHONE} pe call kiya. Trip {ORDER_ID}. Complaint karna hai.",
    "Gym membership: {NAME}, {DOB}, {PHONE}. Fee UPI {UPI} se, UTR {UTR}, receipt {INVOICE}.",
    "Ration card update: head of family {NAME}, Aadhaar {AADHAAR}, address {ADDRESS}, area code alag se likha hai: {PINCODE}",
    "Loan EMI bounce hua, {ACCOUNT} mein balance kam tha. Customer {NAME} ({PHONE}) ko reminder bhej diya. Loan id {INVOICE}.",
    "bro {UPI} pe 500 bhej do, UTR {UTR} wala payment wapas aaya nahi.",
    "Admit card pe roll number {ORDER_ID} hai. Student {NAME}, DOB {DOB}.",
    "Account freeze hai. {NAME}, savings a/c {ACCOUNT}, mob {PHONE}. Aadhaar {AADHAAR} update kar diya tha. Case no {INVOICE}.",
    "{FIRST_NAME} ne bola cheque book {ADDRESS} pe bhejna. Mera email {EMAIL}, aur pan card {PAN} scan kar diya hai.",
]

# --- 60 rows: Devanagari and mixed script ---------------------------------------------------
DEVANAGARI_MIXED = [
    "मेरा नाम {NAME_DEV} है और मेरा आधार नंबर {AADHAAR} है। कृपया मेरा खाता अपडेट करें।",
    "नमस्ते, मैं {NAME_DEV} बोल रहा हूँ। मेरा मोबाइल नंबर {PHONE} है, कृपया इसी पर कॉल करें।",
    "शिकायत: मेरे खाते {ACCOUNT} से बिना बताए पैसे कट गए। मेरा नाम {NAME_DEV}, पता {ADDRESS_DEV}।",
    "ऑर्डर नंबर {ORDER_ID} की डिलीवरी नहीं हुई। प्राप्तकर्ता: {NAME_DEV}, फोन {PHONE}।",
    "पैन कार्ड नंबर {PAN} और जन्मतिथि {DOB} के साथ आवेदन जमा किया। आवेदक: {NAME_DEV}।",
    "आपका ओटीपी {OTP} है। इसे किसी को न बताएं। - ग्राहक {NAME_DEV}",
    "UPI आईडी {UPI} पर पैसे भेजे थे, लेन-देन संख्या {UTR}। अभी तक नहीं पहुंचे। {NAME_DEV}",
    "कृपया ईमेल {EMAIL} पर रसीद भेजें। रसीद संख्या {INVOICE}। ग्राहक: {NAME_DEV}।",
    "पीएफ यूएएन {UAN} के लिए केवाईसी अधूरा है। आधार {AADHAAR} जोड़ें। कर्मचारी {NAME_DEV}।",
    "डिलीवरी का पता: {ADDRESS_DEV}। संपर्क: {NAME_DEV}, {PHONE}।",
    "Hello team, customer {NAME_DEV} ने बताया कि उनका कार्ड {CARD} स्वाइप नहीं हो रहा, expiry {EXPIRY}, CVV {CVV}.",
    "मेरा पता {ADDRESS_DEV} है, इसे बदलना है। आधार {AADHAAR}।",
    "खाता संख्या {ACCOUNT} में जमा राशि की पुष्टि करें। खाताधारक {NAME_DEV}, जन्मतिथि {DOB}।",
    "मुझे {NAME} ने कहा कि PAN {PAN} अपडेट करो।",
    "रिफंड {UPI} पर भेज दीजिए, ऑर्डर {ORDER_ID} रद्द हुआ था।",
    "Customer care को कॉल किया (नंबर {PHONE}), agent ने कहा आधार {AADHAAR} verify होगा। नाम: {NAME}",
    "{NAME_DEV} जी, आपकी पॉलिसी के लिए नॉमिनी का पता {ADDRESS} दर्ज किया गया। संदर्भ संख्या {INVOICE}।",
    "यूटीआर {UTR} से भुगतान सफल रहा। भुगतानकर्ता {NAME_DEV}, मोबाइल {PHONE}।",
]

# --- 60 rows: decoy-heavy (lots of 12-digit IDs that must NOT be masked) ---------------------
DECOY_HEAVY = [
    "Order {ORDER_ID} dispatched. Tracking AWB {ORDER_ID}. Invoice {INVOICE}. Call {PHONE} for help.",
    "Txn ref {UTR} | UTR {UTR} | Order {ORDER_ID} | Aadhaar {AADHAAR}",
    "PF UAN {UAN} credited. Previous UAN {UAN}. Employee {NAME}.",
    "Invoice {INVOICE} for order {ORDER_ID}: shipped to pincode {PINCODE}. No personal details.",
    "Refund ref {UTR} processed for order {ORDER_ID} to UPI {UPI}.",
    "Delivery to {ADDRESS}; AWB {ORDER_ID}; serviceable pincode {PINCODE}.",
    "Case {INVOICE}: customer claims order {ORDER_ID} and UTR {UTR} are the same as the Aadhaar. Real Aadhaar is {AADHAAR}.",
    "Batch update: orders {ORDER_ID}, {ORDER_ID}, {ORDER_ID} marked delivered. Pincodes {PINCODE}, {PINCODE}.",
    "UAN {UAN} / Passbook {INVOICE} / PAN {PAN}.",
    "Statement: NEFT UTR {UTR} credited to a/c {ACCOUNT}; txn id {ORDER_ID}.",
    "Ticket {INVOICE} - customer {NAME} wrote that order {ORDER_ID} was paid with UTR {UTR}; phone {PHONE}.",
    "Warehouse scan: AWB {ORDER_ID} -> bin 14B -> manifest {INVOICE}. Operator {NAME}.",
    "Tracking {ORDER_ID} delivered to pincode {PINCODE}.",
    "Invoice {INVOICE} total Rs 4,999. Order id: {ORDER_ID}. Billing email {EMAIL}.",
    "Reference numbers: UTR {UTR}, UAN {UAN}, order {ORDER_ID}, invoice {INVOICE}.",
    "आदेश संख्या {ORDER_ID}, चालान {INVOICE}, पिनकोड {PINCODE}।",
    "Mera order {ORDER_ID} aur Aadhaar {AADHAAR} dono alag hain; order wala mask mat karna. Mob {PHONE}.",
    "UTR {UTR} wale payment ka invoice {INVOICE} bhejo; card {CARD}",
]

# --- 50 rows: logs and JSON lines -----------------------------------------------------------
LOGS_JSON = [
    '203.0.113.7 - - [11/Dec/2026:10:42:07 +0530] "GET /kyc/verify?aadhaar={AADHAAR_PLAIN}&ref={ORDER_ID} HTTP/1.1" 200 512 "-" "okhttp/4.9"',
    "Dec 11 10:42:07 api-gw-3 kycsvc[2214]: verification failed for user={NAME} pan={PAN} phone={PHONE_PLAIN} txn_id={UTR}",
    '{"level":"warn","msg":"payment retry","upi":"{UPI}","utr":"{UTR}","attempt":3}',
    '{"customer":{"name":"{NAME}","dob":"{DOB}","contact":{"mobile":"{PHONE}","email":"{EMAIL}"}},"order":{"id":"{ORDER_ID}","invoice":"{INVOICE}"}}',
    "{INVOICE},{NAME},{PHONE_PLAIN},{EMAIL},{ORDER_ID},Delivered",
    "INSERT INTO beneficiaries (name, pan, account_no, upi) VALUES ('{NAME}', '{PAN}', '{ACCOUNT}', '{UPI}');",
    "ValueError: invalid OTP {OTP} for mobile {PHONE_PLAIN} (session {INVOICE})",
    "<customer><name>{NAME}</name><aadhaar>{AADHAAR_PLAIN}</aadhaar><orderRef>{ORDER_ID}</orderRef></customer>",
    "beneficiary:\n  name: {NAME}\n  account: {ACCOUNT}\n  upi: {UPI}\ncorrelation_id: {UTR}",
    'POST /v2/cards/tokenize\nContent-Type: application/json\n\n{"pan":"{CARD_PLAIN}","exp":"{EXPIRY}","cvv":"{CVV}","holder":"{NAME}"}',
    r"[consumer-2] offset=88123 key={ORDER_ID} value={\"email\":\"{EMAIL}\",\"otp\":\"{OTP}\"}",
    '{"query":"mutation($p:String!){updatePan(pan:$p)}","variables":{"p":"{PAN}"},"trace":"{UTR}"}',
    'AUDIT user=admin action=VIEW target={NAME} aadhaar={AADHAAR_PLAIN} address="{ADDRESS}" ts=2026-12-11T10:42:07+05:30',
    "To=%2B91{PHONE_PLAIN}&Body=Your+code+is+{OTP}&MessageSid=SM{INVOICE}",
    '  File "/app/user.py", line 88, in lookup\n    raise UserNotFound(email="{EMAIL}", phone="{PHONE_PLAIN}")',
    '{"timestamp":"2026-12-11T10:42:07Z","event":"loan_application","applicant":"{NAME_DEV}","pan":"{PAN}","address":"{ADDRESS_DEV}","bureau_ref":"{ORDER_ID}"}',
]

# --- 30 rows: "realistic" support tickets, one template per row (review and edit these) -------
HANDWRITTEN = [
    "Subject: KYC rejected again!!\nHi team, third time I'm uploading my documents. Name on PAN: {NAME}, PAN {PAN}. Aadhaar is {AADHAAR}. Your app says 'name mismatch' - please check manually. My number is {PHONE}. Application ref {INVOICE}.",
    "Hello, I ordered a phone on 3 Dec, order #{ORDER_ID}, and it's still not delivered. Paid via UPI ({UPI}). Please refund asap. - {NAME}",
    "sir pls help, mere account {ACCOUNT} se 4999 kat gaye lekin recharge nahi hua. number {PHONE}. SBI wali SMS mein ref {UTR} aaya hai",
    "URGENT - fraud alert. Someone called saying he's from the bank and took my OTP {OTP}. After that Rs 25,000 gone from my card {CARD}. Block it now. {NAME}, {PHONE}.",
    "Hi, I want to update my address on my insurance policy. New address: {ADDRESS}. My DOB is {DOB}. Policy number {INVOICE}. Thanks, {NAME}",
    "Agent note: spoke to customer {NAME} (verified DOB {DOB}). Customer wants EMI date change. Loan a/c {ACCOUNT}. Callback on {PHONE} after 6pm.",
    "Refund for order {ORDER_ID} not received. UTR {UTR} shows success but nothing in my account. please check. Contact: {EMAIL}",
    "I got an SMS that my Aadhaar {AADHAAR} will be blocked unless I click a link. Is this real? Reply on {EMAIL}. - {NAME}",
    "my ration card still shows old address. new one is {ADDRESS_DEV}. aadhaar {AADHAAR}. - {NAME_DEV}",
    "Cab driver cancelled and I was charged. Trip id {ORDER_ID}, paid {UPI}, receipt {INVOICE}. my phone {PHONE} pls call back",
    "Hello, PF withdrawal rejected. UAN {UAN}, Aadhaar {AADHAAR}, name {NAME}. Reason: 'bank details mismatch'. My account is {ACCOUNT}.",
    "Dear Sir/Madam, kindly issue duplicate PAN card. PAN: {PAN}, DOB: {DOB}, Name: {NAME}, Mobile {PHONE}, Email {EMAIL}.",
    "Card {CARD} declined online even though limit is fine. exp {EXPIRY}. do NOT ask me for the cvv again. ticket {INVOICE} - {FIRST_NAME}",
    "Please deliver to my office: {ADDRESS}. Contact person {NAME}, {PHONE}. Order {ORDER_ID} is a gift so don't put the invoice {INVOICE} in the box",
    "bhai {FIRST_NAME} ka number {PHONE} hai, usko bol dena payment {UPI} pe kar de, UTR {UTR} aaya tha na?",
    "Complaint against agent: He demanded Aadhaar and PAN copies ({AADHAAR} / {PAN}) on WhatsApp. I refused. Please act. - {NAME}",
    "mera naam {NAME_DEV} hai. मेरे खाते {ACCOUNT} में पेंशन नहीं आई। फोन {PHONE}।",
    "Subject: DOB correction\nMy DOB in your records is wrong. Correct DOB: {DOB}. Proof attached (Aadhaar {AADHAAR}). Customer ID {INVOICE}. Regards {NAME}",
    "wallet topup of 2000 failed but money debited from card {CARD}. txn {UTR}, order {ORDER_ID}. name {NAME}, mob {PHONE}.",
    "Your delivery partner called me from {PHONE} and asked for OTP {OTP}. Is that normal? Order {ORDER_ID}.",
    "Hi, I'm {NAME} writing for my father. His pension a/c {ACCOUNT} needs mobile update to {PHONE}. His Aadhaar is {AADHAAR}.",
    "Request: add nominee. Nominee name {NAME}, relationship: spouse, DOB {DOB}, address {ADDRESS}. Folio {INVOICE}.",
    "Hi, how do I change my registered email from {EMAIL} to my new one? Account verified with PAN {PAN}. Thanks!",
    "paid electricity bill (consumer no {INVOICE}) via {UPI} at 10:42 am, status pending. UTR {UTR}. -{NAME}, {ADDRESS}",
    "Escalation: customer {NAME} has called 5 times regarding order {ORDER_ID}. Call back on {PHONE} or {EMAIL}. Priority high.",
    "Pls note: mobile number updated from {PHONE} to {PHONE}. Verified using OTP {OTP}. Customer {NAME}.",
    "Subject: Loan NOC\nI have closed loan {INVOICE} last month. Please send NOC to {ADDRESS}. Aadhaar {AADHAAR}, PAN {PAN}. {NAME}",
    "App crashed at payment screen and I had to retype my card details ({CARD}, {EXPIRY}). Hope they're not stored. Order {ORDER_ID} shows 'failed'.",
    "mera beta {FIRST_NAME} ka admission form: DOB {DOB}, Aadhaar {AADHAAR}. Phone {PHONE}. fees UTR {UTR}.",
    "Hello, I lost my SIM. Number {PHONE}, registered under {NAME}, alt number {PHONE}. ID proof: Aadhaar {AADHAAR}. Visit address {ADDRESS_DEV}.",
]

TEMPLATES = {
    "hinglish": HINGLISH,
    "devanagari_mixed": DEVANAGARI_MIXED,
    "decoy_heavy": DECOY_HEAVY,
    "logs_json": LOGS_JSON,
    "handwritten": HANDWRITTEN,
}
