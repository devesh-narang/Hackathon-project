"""API key and secret detection (shield/apikeys.py): rules only, no model.

Every key here is built at run time from a seeded random generator and split strings, so no
realistic-looking secret sits in the source (it would trip GitHub's push protection and every
secret scanner). All of them are made up and belong to no account.
"""

import base64
import json
import random
import string

import pytest

from shield import apikeys, cli, engine, rules
from shield.vault import VaultStore

ALNUM = string.ascii_letters + string.digits
URLSAFE = ALNUM + "_-"
UPPER_DIGITS = string.ascii_uppercase + string.digits
HEX = "0123456789abcdef"


def rnd(n: int, alphabet: str = ALNUM, seed: int = 1) -> str:
    rng = random.Random(seed)
    return "".join(rng.choice(alphabet) for _ in range(n))


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def jwt() -> str:
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = b64url(json.dumps({"sub": "1234567890", "name": "Test User"}).encode())
    return f"{header}.{payload}.{rnd(43, URLSAFE)}"


def pem() -> str:
    body = "\n".join(rnd(64, ALNUM + "+/", seed=i) for i in range(5))
    return "-----BEGIN " + "RSA PRIVATE KEY-----\n" + body + "\n-----END " + "RSA PRIVATE KEY-----"


# name -> the token as it should be reported (a function, so nothing is built at import time)
TOKENS = {
    "aws_access_key_id": lambda: "AK" + "IA" + rnd(16, UPPER_DIGITS),
    "github_classic": lambda: "gh" + "p_" + rnd(36),
    "github_oauth": lambda: "gh" + "o_" + rnd(36, seed=2),
    "github_fine_grained": lambda: "github" + "_pat_" + rnd(22) + "_" + rnd(59, seed=3),
    "gitlab": lambda: "gl" + "pat-" + rnd(20, URLSAFE),
    "slack_bot": lambda: (
        "xo" + "xb-" + rnd(11, string.digits) + "-" + rnd(12, string.digits, 2) + "-" + rnd(24)
    ),
    "slack_app": lambda: (
        "xa"
        + "pp-1-"
        + rnd(11, UPPER_DIGITS)
        + "-"
        + rnd(12, string.digits, 2)
        + "-"
        + rnd(32, string.ascii_lowercase + string.digits, 3)
    ),
    "slack_webhook": lambda: (
        "https://hooks.slack.com/services/T"
        + rnd(9, UPPER_DIGITS)
        + "/B"
        + rnd(10, UPPER_DIGITS, 2)
        + "/"
        + rnd(24)
    ),
    "google": lambda: "AI" + "za" + rnd(35, URLSAFE),
    "openai_project": lambda: "sk-" + "proj-" + rnd(64, URLSAFE),
    "openai_legacy": lambda: "sk-" + rnd(20) + "T3Blbk" + "FJ" + rnd(20, seed=2),
    "openai_48": lambda: "sk-" + rnd(48),
    "anthropic": lambda: "sk-" + "ant-api03-" + rnd(93, URLSAFE),
    "stripe_secret": lambda: "sk_" + "live_" + rnd(24),
    "stripe_restricted": lambda: "rk_" + "test_" + rnd(24),
    "stripe_webhook": lambda: "whsec_" + rnd(32),
    "razorpay": lambda: "rzp_" + "live_" + rnd(14),
    "sendgrid": lambda: "SG." + rnd(22, URLSAFE) + "." + rnd(43, URLSAFE, 2),
    "hugging_face": lambda: "hf_" + rnd(34),
    "pypi": lambda: "py" + "pi-AgEIcHlwaS5vcmc" + rnd(70, URLSAFE),
    "npm": lambda: "npm_" + rnd(36),
    "twilio_api_key": lambda: "SK" + rnd(32, HEX),
    "telegram_bot": lambda: rnd(9, string.digits) + ":" + rnd(35, URLSAFE),
    "discord_bot": lambda: (
        "M" + rnd(23, URLSAFE) + "." + rnd(6, URLSAFE, 2) + "." + rnd(27, URLSAFE, 3)
    ),
    "mailchimp": lambda: rnd(32, HEX) + "-" + "us21",
    "square_access": lambda: "sq0" + "atp-" + rnd(22, URLSAFE),
    "square_secret": lambda: "sq0" + "csp-" + rnd(43, URLSAFE),
    "jwt": jwt,
}


def api_key_spans(text: str):
    return [s for s in rules.find_spans(text) if s.label == "API_KEY" and s.action == "masked"]


def hidden(text: str) -> list[str]:
    return [text[s.start : s.end] for s in api_key_spans(text)]


# --- provider formats: found exactly, wherever they sit ---


@pytest.mark.parametrize("name", sorted(TOKENS))
def test_provider_format_is_found_exactly(name):
    token = TOKENS[name]()
    for template in (
        "{}",
        "key is {} ok",
        'export KEY="{}"',
        "see {}, then",
        "(({}))",
        "line1\n{}\nline3",
    ):
        text = template.format(token)
        assert hidden(text) == [token], (name, template)


@pytest.mark.parametrize("name", sorted(TOKENS))
def test_the_token_never_survives_masking_and_comes_back_on_restore(name):
    token = TOKENS[name]()
    text = f"please use {token} to call it"
    store = VaultStore()
    result = engine.redact(text, "regex", "ai_prompt", store=store)
    assert token not in result.masked_text and "[API_KEY_1]" in result.masked_text
    assert result.fallback_used is False and all(s.source == "rule" for s in result.spans)
    assert engine.restore(result.masked_text, result.vault_id, store=store).restored_text == text


def test_azure_storage_key_value_only():
    value = base64.b64encode(random.Random(5).randbytes(64)).decode()  # 88 chars ending in ==
    text = (
        f"DefaultEndpointsProtocol=https;AccountName=acme;AccountKey={value};EndpointSuffix=x.net"
    )
    assert hidden(text) == [value]


def test_private_key_block_is_hidden_whole_and_a_public_key_is_not():
    block = pem()
    assert hidden(f"before\n{block}\nafter") == [block]
    public = "-----BEGIN " + "PUBLIC KEY-----\n" + rnd(64) + "\n-----END " + "PUBLIC KEY-----"
    assert hidden(public) == []


def test_truncated_private_key_block_is_still_hidden():
    block = pem().split("-----END")[0]  # the END line was cut off by a paste
    assert len(hidden(block)) == 1


def test_basic_credential_is_hidden_but_the_header_name_stays():
    encoded = base64.b64encode(b"deploy-bot:s3cr3tPassw0rd").decode()
    text = f"Authorization: Basic {encoded}"
    assert hidden(text) == [encoded]
    not_credentials = base64.b64encode(b"just some words without a colon").decode()
    assert hidden(f"Authorization: Basic {not_credentials}") == []


def test_jwt_must_decode_to_a_json_header():
    token = jwt()
    assert hidden(f"cookie={token}") == [token]
    assert hidden(f"Authorization: Bearer {token}") == [token]
    fake = "eyJ" + rnd(20, URLSAFE) + "." + rnd(20, URLSAFE) + "." + rnd(20, URLSAFE)
    assert hidden(fake) == []  # looks like a JWT but the header is not JSON


# --- a value next to a secret-ish name ---

VALUE = rnd(32)
ASSIGNMENTS = [
    'api_key = "{}"',
    "API_KEY={}",
    '"apiKey": "{}"',
    "secret_key: {}",
    "client_secret='{}'",
    "X-API-Key: {}",
    "https://api.example.test/v1/items?api_key={}&limit=10",
    "auth_token => '{}'",
    "ACCESS_TOKEN={}",
    "Authorization: Bearer {}",
    "token={}",
    "aws_secret_access_key = {}",
    "const secret = `{}`;",
]


@pytest.mark.parametrize("template", ASSIGNMENTS)
def test_random_value_next_to_a_secret_name_is_hidden_and_the_name_stays(template):
    text = template.format(VALUE)
    assert hidden(text) == [VALUE]
    masked = engine.redact(text, "regex", "ai_prompt", store=VaultStore()).masked_text
    assert masked == template.format("[API_KEY_1]")  # only the value changed


def test_a_full_stop_after_the_value_is_not_part_of_the_key():
    assert hidden(f"set token={VALUE}.") == [VALUE]


# --- look-alikes stay visible (the accuracy half) ---

DECOYS = [
    "commit " + rnd(40, HEX),  # a git SHA
    "sha256: " + rnd(64, HEX, 2),
    "md5 " + rnd(32, HEX, 3),
    "request_id=" + rnd(32, HEX, 4),
    "id 123e4567-e89b-12d3-a456-426614174000",
    "trace_id: " + rnd(32, HEX, 5) + " span_id: " + rnd(16, HEX, 6),
    "data:image/png;base64," + base64.b64encode(random.Random(7).randbytes(120)).decode(),
    "Order 234123412346 shipped, UTR 123456789012",
    "aadhaar 2341 2341 2346 and PAN ABCPE1234F",
    "API_KEY=your_api_key_here",
    "api_key: <YOUR_API_KEY>",
    "api_key = ${API_KEY}",
    'api_key = os.environ["API_KEY"]',
    "token = process.env.STRIPE_SECRET_KEY",
    "secret = settings.SECRET_KEY_FOR_SIGNING",
    "api_key = xxxxxxxxxxxxxxxxxxxxxxxx",
    'api_key = "short"',
    'secret = "my-super-long-secret-name-here"',  # words, no digits or capitals
    'password = "' + rnd(24) + '"',  # a password is not an API key
    "primary_key = " + rnd(24, seed=2),
    "cache_key = user_profile_" + rnd(20, seed=3),
    "idempotency_key=" + rnd(32, seed=4),
    "csrf_token = " + rnd(40, seed=5),
    "next_page_token=" + rnd(40, seed=6),
    "The task-based risk-adjusted-return-on-capital-model-version-2 is used.",
    "skip-navigation-link-to-the-main-content-of-this-page",
    "sk-learn is a library; see sk-" + "x" * 48,
    "pk_" + "live_" + rnd(24, seed=8),  # Stripe publishable keys are public by design
    "github " + "pat" + " is the name of the setting",
    "Bearer token expired",
    "Authorization: Bearer <token>",
    "the secret is out, the token is valid, the api key is rotated monthly",
]


@pytest.mark.parametrize("text", DECOYS)
def test_look_alikes_are_not_hidden_as_keys(text):
    assert hidden(text) == [], text


def test_none_of_the_decoys_is_masked_as_anything_else_by_this_feature():
    # The key rules add no other label: digits and capitals inside decoys stay as before.
    for text in DECOYS[:7]:
        assert all(s.label != "API_KEY" for s in rules.find_spans(text))


def test_many_random_look_alikes_in_prose_are_never_hidden():
    rng = random.Random(11)
    shapes = [
        lambda: rnd(40, HEX, rng.randrange(10**6)),
        lambda: rnd(64, HEX, rng.randrange(10**6)),
        lambda: str(__import__("uuid").UUID(int=rng.getrandbits(128), version=4)),
        lambda: base64.b64encode(rng.randbytes(rng.randrange(18, 60))).decode(),
        lambda: rnd(rng.randrange(20, 70), ALNUM, rng.randrange(10**6)),
    ]
    names = [
        "sha",
        "checksum",
        "commit",
        "hash",
        "request_id",
        "session_id",
        "trace",
        "etag",
        "digest",
        "id",
    ]
    for i in range(4000):
        value = shapes[i % len(shapes)]()
        text = f"{rng.choice(names)}={value} and also {rng.choice(names)}: {value}"
        assert hidden(text) == [], text


# --- how it fits with the rest of the engine ---


def test_digits_inside_a_key_are_not_reported_as_an_aadhaar_or_phone():
    token = "gh" + "p_" + "234123412346" + rnd(24)  # a Verhoeff-valid 12-digit run inside a key
    spans = [
        (s.label, s.start, s.end) for s in rules.find_spans(f"note {token}") if s.action == "masked"
    ]
    assert spans == [("API_KEY", 5, 5 + len(token))]


def test_same_key_same_placeholder_and_keys_are_case_sensitive():
    key = "gh" + "p_" + rnd(36)
    flipped = key[:5] + key[5:].swapcase()
    store = VaultStore()
    out = engine.redact(f"{key} then {key} then {flipped}", "regex", "ai_prompt", store=store)
    assert out.masked_text == "[API_KEY_1] then [API_KEY_1] then [API_KEY_2]"


def test_other_presets_never_show_any_part_of_the_key():
    key = "sk-" + "proj-" + rnd(64, URLSAFE)
    support = engine.redact(f"use {key}", "regex", "support_screen").masked_text
    assert support == "use [API_KEY]"
    logged = engine.redact(f"use {key}", "regex", "log_file").masked_text
    assert logged.startswith("use [API_KEY:") and key[:10] not in logged and key[-6:] not in logged


def test_find_api_keys_offsets_index_the_given_text():
    token = "hf_" + rnd(34)
    text = f"x {token} y"
    assert apikeys.find_api_keys(text) == [(2, 2 + len(token), apikeys.CONF_FORMAT)]


def test_a_long_text_is_fast_enough():
    import time

    text = ("lorem ipsum dolor sit amet, consectetur adipiscing elit " * 2000) + " api_key=" + VALUE
    start = time.perf_counter()
    assert hidden(text) == [VALUE]
    assert time.perf_counter() - start < 2.0


# --- the command line finds them too, and never prints one ---


def test_cli_scan_reports_keys_by_default_without_printing_the_value(tmp_path, capsys, monkeypatch):
    token = "gh" + "p_" + rnd(36)
    (tmp_path / "config.py").write_text(f'TOKEN = "{token}"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    code = cli.main(["scan", "."])
    out = capsys.readouterr()
    assert code == 1 and "config.py:1:" in out.out and "API_KEY" in out.out
    assert token not in out.out + out.err and token[:8] not in out.out + out.err


# --- found by probing: symbols in the value, file names, names with a suffix, AWS ids ---

SYMBOLS = rnd(14, seed=4) + "!@#$%^&*(" + rnd(10, seed=5)


def test_a_key_with_symbols_is_hidden_whole_not_cut_at_the_first_symbol():
    text = f"SECRET_KEY = 'django-insecure-{SYMBOLS}'"
    assert hidden(text) == ["django-insecure-" + SYMBOLS]
    assert hidden('{"token": "' + SYMBOLS + '"}') == [SYMBOLS]


NOT_KEYS = [
    'api_key_file = "credentials-production-2024.json"',  # a file name
    "private_key_path = /etc/ssl/private/server-2024-prod.pem",
    'secret_name = "prod-database-credentials-2024"',  # a name made of words
    'token_url = "https://auth.example.test/oauth2/token"',
    'client_secret_id = "' + rnd(24, seed=6) + '"',  # an id, not the secret
    'secret = "The quick brown fox jumps over 13 lazy dogs"',  # has spaces
    "access_key_expires = " + rnd(24, seed=7),
]


@pytest.mark.parametrize("text", NOT_KEYS)
def test_names_with_a_suffix_and_file_names_are_not_keys(text):
    assert hidden(text) == [], text


def test_aws_user_role_and_group_ids_are_not_credentials():
    for prefix in ("AI" + "DA", "AR" + "OA", "AG" + "PA"):
        assert hidden("id " + prefix + rnd(16, UPPER_DIGITS)) == []
    assert hidden("key " + "AS" + "IA" + rnd(16, UPPER_DIGITS)) != []  # temporary credentials


def test_symbols_inside_a_key_do_not_split_it_into_other_findings():
    text = f"SECRET_KEY = 'django-insecure-{SYMBOLS}'"
    labels = [(s.label) for s in rules.find_spans(text) if s.action == "masked"]
    assert labels == ["API_KEY"]


# Found by scanning 15,000 files of third-party code: identifiers and types next to a "token" or
# "key" name are code, not secrets. A random key almost always has a digit or a symbol; these
# never do.
CODE = [
    "const tokenIsKeyword = tokenIsKeywordOrIdentifier(type);",
    "readonly cancellationToken: CancellationTokenSource;",
    "const nullCancellationToken: CancellationToken;",
    "type TemplateLiteralToken = TemplateHeadOrMiddleOrTail | PseudoLiteral;",
    "const privateKeyNames = getPrivateKeyNamesFromEnvironment(processEnv)",
    "interface PrivateKeyExportOptions<T extends PrivateKeyExportType = PrivateKeyFormat> {",
    "this.secretKey = createSecretKeyFromConfiguration(options)",
    "auth_token = get_authentication_token_from_session",
    "access_token: AccessTokenResponseWithRefresh",
    "let tokensAndCommentsInt32 = new Int32Array(requiredLen32)",  # a number inside a name
    "this.lastTokEnd = this.state.tokenStart; secret = this.config.apiSecret2",
    'INVALID_PRIVATE_KEY: "https://github.com/dotenvx/dotenvx/issues/1234/comments"',  # a URL
    "api_key = os.getenv.path/to/value1",
]


@pytest.mark.parametrize("text", CODE)
def test_code_identifiers_next_to_a_secret_name_are_not_keys(text):
    assert hidden(text) == [], text


def test_a_key_with_only_letters_is_the_known_blind_spot():
    # Honest limit, kept as a test so it is a decision and not an accident: letters only means
    # it cannot be told from an identifier, so it stays visible unless it has a known prefix.
    assert hidden("api_key = " + rnd(32, string.ascii_letters, seed=9)) == []
    assert hidden("key " + "gh" + "p_" + rnd(36, string.ascii_letters, seed=9)) != []


# --- found in the final review: very long values and blocks are hidden whole ---


def test_a_long_value_next_to_a_secret_name_is_hidden_whole():
    for size in (600, 4000, 9000):  # 9000 is past the 8,192-character matching window
        value = rnd(size, ALNUM + "+/", seed=size)
        text = f'secret_key = "{value}" and more text'
        assert hidden(text) == [value], size
        bare = f"SECRET_TOKEN={value}\nnext line"
        assert hidden(bare) == [value], size


def test_a_long_private_key_block_is_hidden_whole():
    body = "\n".join(rnd(64, ALNUM + "+/", seed=i) for i in range(190))  # about 12 KB
    block = (
        "-----BEGIN "
        + "PGP PRIVATE KEY BLOCK-----\n"
        + body
        + "\n-----END "
        + "PGP PRIVATE KEY BLOCK-----"
    )
    assert hidden(f"before\n{block}\nafter") == [block]
    cut = block.split("-----END")[0]  # a paste cut off before the END line
    assert hidden(cut) == [cut]


def test_many_assignment_names_in_a_huge_file_stay_fast():
    import time

    line = "x.token=" + "q" * 300 + "\n"  # looks like an assignment, no real key
    text = line * 3000  # about 1 MB
    start = time.perf_counter()
    apikeys.find_api_keys(text)
    assert time.perf_counter() - start < 5.0


# --- the speed gate must never hide a real key from the provider patterns ---


@pytest.mark.parametrize("name", sorted(set(TOKENS) - {"jwt"}))  # a JWT is not a provider format
def test_the_provider_gate_lets_every_provider_format_through(name):
    assert apikeys._PROVIDER_HINT.search(TOKENS[name]()), name


def test_the_provider_gate_lets_the_azure_key_and_slack_webhook_through():
    azure = "AccountKey=" + base64.b64encode(random.Random(5).randbytes(64)).decode()
    assert apikeys._PROVIDER_HINT.search(azure)
    assert apikeys._PROVIDER_HINT.search("accountkey=" + "A" * 86 + "==")  # any case
    assert apikeys._PROVIDER_HINT.search("https://hooks.slack.com/services/T0/B0/x")


def test_every_provider_pattern_starts_with_a_gated_literal():
    # If a new pattern is added without extending the gate, its own sample must fail here.
    azure = "AccountKey=" + base64.b64encode(random.Random(5).randbytes(64)).decode()
    samples = [t() for t in TOKENS.values() if t is not jwt] + [azure]
    for pattern in apikeys._PROVIDER_PATTERNS:
        hits = [x for x in samples if pattern.search(x)]
        assert hits, pattern.pattern  # every pattern has a sample in TOKENS
        assert all(apikeys._PROVIDER_HINT.search(x) for x in hits), pattern.pattern
