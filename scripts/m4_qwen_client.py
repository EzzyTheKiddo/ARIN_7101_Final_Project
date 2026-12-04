"""Send one non-streaming request to the fixed Qwen pilot model."""

from base64 import b64encode
from dataclasses import dataclass, field
import http.client
import json
from pathlib import Path
import re
from threading import local
from time import perf_counter
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, getproxies, proxy_bypass


MODEL = "qwen3.7-flash-2026-07-15"
DEFAULT_BASE_URL = "https://cn-hongkong.dashscope.aliyuncs.com/compatible-mode/v1"
MAX_COMPLETION_TOKENS = 32
_CHAT_PATH = "/compatible-mode/v1/chat/completions"
_OFFICIAL_HOST = re.compile(
    r"(?:cn-hongkong\.dashscope\.aliyuncs\.com|"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.cn-hongkong\.maas\.aliyuncs\.com)"
)
_TIMEOUT_SECONDS = 60
_MAX_RESPONSE_BYTES = 1_048_576
_CONNECTION = local()


class ConfigurationError(ValueError):
    """A configuration error safe to show without disclosing credentials."""


@dataclass(frozen=True)
class Settings:
    base_url: str = field(repr=False)
    api_key: str = field(repr=False)

    def __post_init__(self):
        try:
            url = urlsplit(self.base_url)
            host = url.hostname or ""
            official = (
                _OFFICIAL_HOST.fullmatch(host)
                and url.scheme == "https"
                and url.port in (None, 443)
                and url.username is None
                and url.password is None
                and not (url.query or url.fragment)
            )
        except (TypeError, ValueError):
            official = False
        if not official:
            raise ConfigurationError("Set DASHSCOPE_BASE_URL to an official HTTPS Hong Kong endpoint.")
        if not self.api_key or not re.fullmatch(r"[!-~]+", self.api_key):
            raise ConfigurationError("Set DASHSCOPE_API_KEY in the local .env file.")
        object.__setattr__(self, "base_url", "https://" + host + "/compatible-mode/v1")


def load_settings(env_file):
    """Read only the relevant variables from the local dotenv file."""
    try:
        lines = Path(env_file).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        raise ConfigurationError("Cannot read the local .env file.") from None

    values = {}
    for line in lines:
        name, separator, value = line.strip().removeprefix("export ").partition("=")
        name = name.strip()
        if name not in ("DASHSCOPE_API_KEY", "DASHSCOPE_BASE_URL"):
            continue
        if not separator or name in values:
            raise ConfigurationError(f"Invalid or repeated {name} in the local .env file.")
        value = value.strip()
        if value.startswith(("'", '"')):
            if len(value) < 2 or value[-1] != value[0]:
                raise ConfigurationError(f"Invalid quotes for {name} in the local .env file.")
            value = value[1:-1]
        values[name] = value

    base_url = (values.get("DASHSCOPE_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    return Settings(base_url=base_url, api_key=values.get("DASHSCOPE_API_KEY", ""))


def request_payload(messages):
    """Build the fixed Chat Completions request fields without credentials."""
    return {
        "model": MODEL,
        "messages": messages,
        "enable_thinking": False,
        "stream": False,
        "temperature": 0,
        "max_completion_tokens": MAX_COMPLETION_TOKENS,
        "response_format": {"type": "json_object"},
    }


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _redact(value, secret, encoded_secret):
    if isinstance(value, dict):
        return {
            _redact(key, secret, encoded_secret): _redact(item, secret, encoded_secret)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item, secret, encoded_secret) for item in value]
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]").replace(encoded_secret, "[REDACTED]")
    return value


def _new_connection(host):
    proxy_url = getproxies().get("https")
    if not proxy_url or proxy_bypass(host):
        return http.client.HTTPSConnection(host, timeout=_TIMEOUT_SECONDS)
    proxy = urlsplit(proxy_url if "://" in proxy_url else "http://" + proxy_url)
    if proxy.scheme != "http" or not proxy.hostname:
        # Preserve urllib's proxy behavior for non-HTTP proxies.
        return None
    headers = {}
    if proxy.username is not None:
        credentials = unquote(proxy.username) + ":" + unquote(proxy.password or "")
        headers["Proxy-Authorization"] = "Basic " + b64encode(credentials.encode()).decode("ascii")
    connection = http.client.HTTPSConnection(proxy.hostname, proxy.port or 80, timeout=_TIMEOUT_SECONDS)
    # CONNECT carries only proxy credentials. The bearer key is sent over TLS to host.
    connection.set_tunnel(host, 443, headers=headers)
    return connection


def _connection_for(host):
    if getattr(_CONNECTION, "host", None) != host:
        old = getattr(_CONNECTION, "connection", None)
        if old is not None:
            old.close()
        _CONNECTION.connection = _new_connection(host)
        _CONNECTION.host = host
    return _CONNECTION.connection


def _post(settings, body):
    host = urlsplit(settings.base_url).hostname
    headers = {
        "Authorization": "Bearer " + settings.api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    connection = _connection_for(host)
    if connection is None:
        url = settings.base_url + "/chat/completions"
        request = Request(url, data=body, headers=headers, method="POST")
        try:
            with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
                return response.status, response.read(_MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            with error:
                return error.code, error.read(_MAX_RESPONSE_BYTES + 1)

    try:
        connection.request("POST", _CHAT_PATH, body=body, headers=headers)
        with connection.getresponse() as response:
            data = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(data) > _MAX_RESPONSE_BYTES:
                connection.close()
            return response.status, data
    except (OSError, http.client.HTTPException, ValueError):
        # A broken socket can leave billing ambiguous. Never resend this request.
        connection.close()
        _CONNECTION.host = None
        raise


def send_request(settings, messages):
    """Make one request without redirects or retries and return a safe record."""
    body = json.dumps(request_payload(messages), ensure_ascii=False).encode("utf-8")
    started = perf_counter()
    record = dict.fromkeys(
        ["http_status", "elapsed_ms", "content", "usage", "request_id", "finish_reason", "model", "raw_response",
         "error_code"]
    )
    try:
        record["http_status"], raw = _post(settings, body)
    except (OSError, http.client.HTTPException, ValueError):
        record["status"] = "transport_error"
        return record | {"elapsed_ms": round((perf_counter() - started) * 1000, 3)}

    http_error = not 200 <= record["http_status"] < 300
    record.update(elapsed_ms=round((perf_counter() - started) * 1000, 3),
                  status="http_error" if http_error else "invalid_response")
    if len(raw) > _MAX_RESPONSE_BYTES:
        return record
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            return record
        data = _redact(data, settings.api_key, quote(settings.api_key, safe=""))
    except (ValueError, RecursionError):
        return record
    if http_error:
        error = data.get("error", data)
        code = error.get("code") if isinstance(error, dict) else None
        if isinstance(code, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]{0,79}", code):
            record["error_code"] = code
        return record

    record.update(
        raw_response=data,
        request_id=data.get("id"),
        model=data.get("model"),
        usage=data.get("usage"),
    )
    choices = data.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return record
    choice = choices[0]
    message = choice.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    record.update(content=content if isinstance(content, str) else None, finish_reason=choice.get("finish_reason"))
    if isinstance(content, str):
        record["status"] = "ok"
    return record
