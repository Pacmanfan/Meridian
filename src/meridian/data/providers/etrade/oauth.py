"""OAuth 1.0a request signing with HMAC-SHA1 (RFC 5849), as E*TRADE requires.

E*TRADE: "The only supported value is HMAC-SHA1"; the timestamp must be
"accurate to within five minutes"; ``oauth_callback`` "must always be set to
'oob'" (https://apisb.etrade.com/docs/api/authorization/request_token.html).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from urllib.parse import parse_qsl, quote, urlsplit


def percent_encode(value: object) -> str:
    """RFC 5849 section 3.6: everything except ALPHA, DIGIT, '-', '.', '_', '~'."""
    return quote(str(value), safe="")


def base_string_uri(url: str) -> str:
    """RFC 5849 section 3.4.1.2: scheme and host in lower case, default port
    dropped, no query or fragment."""
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    port = parts.port
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        host = f"{host}:{port}"
    return f"{scheme}://{host}{parts.path or '/'}"


def normalized_parameters(params: list[tuple[str, str]]) -> str:
    """RFC 5849 section 3.4.1.3.2: encode, sort by name then value, join."""
    encoded = sorted((percent_encode(k), percent_encode(v)) for k, v in params)
    return "&".join(f"{k}={v}" for k, v in encoded)


def signature_base_string(method: str, url: str, oauth_params: dict[str, str]) -> str:
    query = parse_qsl(urlsplit(url).query, keep_blank_values=True)
    params = list(query) + [(k, v) for k, v in oauth_params.items() if k not in ("oauth_signature", "realm")]
    return "&".join((method.upper(), percent_encode(base_string_uri(url)),
                     percent_encode(normalized_parameters(params))))


def hmac_sha1(base_string: str, consumer_secret: str, token_secret: str = "") -> str:
    key = f"{percent_encode(consumer_secret)}&{percent_encode(token_secret)}".encode()
    digest = hmac.new(key, base_string.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


@dataclass(frozen=True)
class ConsumerCredentials:
    key: str
    secret: str

    def __repr__(self) -> str:  # never show the values
        return "ConsumerCredentials(<redacted>)"


def authorization_header(method: str, url: str, consumer: ConsumerCredentials, *,
                         token: str | None = None, token_secret: str = "",
                         extra: dict[str, str] | None = None, timestamp: int,
                         nonce: str | None = None) -> str:
    """The ``Authorization`` header value for one signed request."""
    oauth = {
        "oauth_consumer_key": consumer.key,
        "oauth_nonce": nonce or secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(timestamp),
    }
    if token is not None:
        oauth["oauth_token"] = token
    oauth.update(extra or {})
    oauth["oauth_signature"] = hmac_sha1(signature_base_string(method, url, oauth),
                                         consumer.secret, token_secret)
    fields = ",".join(f'{k}="{percent_encode(v)}"' for k, v in sorted(oauth.items()))
    return f'OAuth realm="",{fields}'


def parse_token_response(body: bytes) -> dict[str, str]:
    """``oauth_token=...&oauth_token_secret=...`` (form-encoded) as a dict."""
    return dict(parse_qsl(body.decode("utf-8").strip(), keep_blank_values=True))
