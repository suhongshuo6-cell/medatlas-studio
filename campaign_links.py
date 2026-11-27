"""Build offline attribution links for a public institutional landing page."""
import ipaddress
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def normalize_landing_url(raw: str) -> str:
    if raw is None or raw == "":
        return ""
    if not isinstance(raw, str) or len(raw) > 1800:
        raise ValueError("请填写有效的机构官方咨询页地址。")
    url = raw.strip()
    if not url:
        return ""
    message = "咨询页请使用公开的 HTTPS 网页地址，例如 https://hospital.example/international。"
    if re.search(r"[\s\\\x00-\x1f\x7f]", url):
        raise ValueError(message)
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        _ = parts.port
        if parts.scheme != "https" or parts.username is not None or parts.password is not None or "." not in host:
            raise ValueError(message)
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            labels = host.rstrip(".").encode("idna").decode("ascii").split(".")
            if any(not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label) for label in labels):
                raise ValueError(message)
        else:
            if not ip.is_global:
                raise ValueError(message)
    except (ValueError, UnicodeError) as exc:
        raise ValueError(message) from exc
    return url


def tracking_url(landing_url: str, run_id: str, channel: str, revision: int) -> str:
    if not landing_url:
        return ""
    parts = urlsplit(normalize_landing_url(landing_url))
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_")]
    query.extend([
        ("utm_source", channel),
        ("utm_medium", "organic_social"),
        ("utm_campaign", str(run_id)),
        ("utm_content", f"{channel}-v{revision}"),
    ])
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
