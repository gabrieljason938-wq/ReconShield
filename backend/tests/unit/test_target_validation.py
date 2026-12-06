import ipaddress
from unittest.mock import patch
import pytest

from backend.app.services.target_validation import (
    PinnedTarget,
    TargetValidationError,
    TargetValidator,
    ValidationFailureCode,
    matches_lab_scope,
    normalize_and_parse_target,
    validate_ip_address,
)


# ------------------------------------------------------------------------------
# 1. Parsing & Normalization Unit Tests
# ------------------------------------------------------------------------------


def test_reject_non_http_schemes():
    invalid_schemes = [
        "ftp://example.com",
        "file:///etc/passwd",
        "gopher://example.com:70",
        "javascript:alert(1)",
        "data:text/html,<html>",
        "ws://example.com/socket",
        "wss://example.com/socket",
        "ldap://example.com",
        "dict://example.com",
        "example.com",  # scheme missing
    ]
    for url in invalid_schemes:
        with pytest.raises(TargetValidationError) as exc:
            normalize_and_parse_target(url)
        assert exc.value.validation_code == ValidationFailureCode.INVALID_SCHEME.value


def test_reject_userinfo_credentials():
    credential_urls = [
        "http://user:pass@example.com",
        "https://admin:secret@example.com:8443/api",
        "http://user@example.com/test",
        "https://:secret@example.com",
    ]
    for url in credential_urls:
        with pytest.raises(TargetValidationError) as exc:
            normalize_and_parse_target(url)
        assert exc.value.validation_code == ValidationFailureCode.CREDENTIALS_DISALLOWED.value


def test_reject_control_characters_and_malformed():
    malformed = [
        "http://example.com\x00/test",
        "http://example.com\r\nHeader: Injection",
        "http://example.com\t/path",
        "http://example .com",
        "",
        "   ",
    ]
    for url in malformed:
        with pytest.raises(TargetValidationError) as exc:
            normalize_and_parse_target(url)
        assert exc.value.validation_code == ValidationFailureCode.MALFORMED_URL.value


def test_reject_oversized_hostnames_and_labels():
    # RFC 1035: Label max 63 characters
    long_label = "a" * 64
    with pytest.raises(TargetValidationError) as exc:
        normalize_and_parse_target(f"http://{long_label}.example.com")
    assert exc.value.validation_code == ValidationFailureCode.INVALID_HOSTNAME.value

    # RFC 1035: Full hostname max 253 characters
    labels = ["a" * 60 for _ in range(5)]
    long_host = ".".join(labels)  # 304 chars
    with pytest.raises(TargetValidationError) as exc:
        normalize_and_parse_target(f"http://{long_host}")
    assert exc.value.validation_code == ValidationFailureCode.INVALID_HOSTNAME.value


def test_reject_port_outside_allowlist():
    disallowed_ports = [
        "http://example.com:21",
        "http://example.com:22",
        "http://example.com:25",
        "http://example.com:3306",
        "http://example.com:6379",
        "http://example.com:9200",
    ]
    allowed_ports = [80, 443, 8080, 8443]
    for url in disallowed_ports:
        with pytest.raises(TargetValidationError) as exc:
            normalize_and_parse_target(url, allowed_ports=allowed_ports)
        assert exc.value.validation_code == ValidationFailureCode.PORT_NOT_ALLOWED.value


def test_normalize_target_url():
    # Trailing dot stripped, default port omitted, fragment removed, path defaulted to /
    res1 = normalize_and_parse_target("HTTP://EXAMPLE.COM./#fragment")
    assert res1.scheme == "http"
    assert res1.hostname == "example.com"
    assert res1.port == 80
    assert res1.path == "/"
    assert res1.normalized_url == "http://example.com/"

    # Default HTTPS port 443 omitted
    res2 = normalize_and_parse_target("https://Example.Com:443/api/v1?test=1")
    assert res2.normalized_url == "https://example.com/api/v1?test=1"

    # Non-default allowed port preserved
    res3 = normalize_and_parse_target("http://api.example.com:8080/probe")
    assert res3.normalized_url == "http://api.example.com:8080/probe"


# ------------------------------------------------------------------------------
# 2. IP-Literal Obfuscation Tricks Unit Tests
# ------------------------------------------------------------------------------


def test_reject_ip_literal_tricks():
    tricks = [
        ("http://2130706433/", "decimal integer IP"),  # 127.0.0.1
        ("http://0x7f000001/", "hexadecimal IP"),      # 127.0.0.1
        ("http://0x7f.0.0.1/", "hex octet IP"),
        ("http://0177.0.0.1/", "octal IP"),            # 127.0.0.1
        ("http://127.1/", "shortened IPv4"),           # 127.0.0.1
        ("http://10.1/", "shortened IPv4"),            # 10.0.0.1
        ("http://[::1]/", "bracketed IPv6"),
        ("http://[::ffff:127.0.0.1]/", "bracketed IPv6"),
        ("http://[2001:db8::1]/", "bracketed IPv6"),
    ]
    for url, desc in tricks:
        with pytest.raises(TargetValidationError) as exc:
            normalize_and_parse_target(url)
        assert exc.value.validation_code == ValidationFailureCode.IP_LITERAL_DISALLOWED.value, f"Failed for {desc}"


def test_reject_special_use_and_local_hostnames():
    special_hosts = [
        "http://localhost/",
        "http://service.localhost/",
        "http://backend.internal/",
        "http://printer.local/",
        "http://gateway.lan/",
        "http://node.home.arpa/",
        "http://hidden.onion/",
    ]
    for url in special_hosts:
        with pytest.raises(TargetValidationError) as exc:
            normalize_and_parse_target(url, allowed_lab_scopes=[])
        assert exc.value.validation_code == ValidationFailureCode.SSRF_BLOCKED.value


# ------------------------------------------------------------------------------
# 3. SSRF IP Validation Unit Tests
# ------------------------------------------------------------------------------


def test_validate_ip_address_blocking():
    blocked_ips = [
        # Loopback
        ("127.0.0.1", "loopback"),
        ("127.0.0.254", "loopback"),
        ("::1", "loopback IPv6"),

        # Unspecified
        ("0.0.0.0", "unspecified"),
        ("::", "unspecified IPv6"),

        # RFC 1918 Private
        ("10.0.0.1", "private 10.x"),
        ("10.254.10.5", "private 10.x"),
        ("172.16.0.1", "private 172.16.x"),
        ("172.31.255.254", "private 172.31.x"),
        ("192.168.0.1", "private 192.168.x"),
        ("192.168.100.50", "private 192.168.x"),

        # Link-local & Cloud Metadata
        ("169.254.169.254", "cloud metadata"),
        ("169.254.170.2", "AWS ECS metadata"),
        ("169.254.1.1", "link-local"),
        ("fe80::1", "IPv6 link-local"),
        ("fd00:ec2::254", "AWS IPv6 metadata"),

        # IPv6 Unique Local (RFC 4193)
        ("fc00::1", "IPv6 unique local"),
        ("fd12:3456:789a::1", "IPv6 unique local"),

        # Multicast & Reserved
        ("224.0.0.1", "multicast"),
        ("ff02::1", "IPv6 multicast"),
        ("240.0.0.1", "reserved"),

        # IPv4-mapped IPv6
        ("::ffff:127.0.0.1", "IPv4-mapped loopback"),
        ("::ffff:10.0.0.1", "IPv4-mapped private"),
        ("::ffff:169.254.169.254", "IPv4-mapped metadata"),
        ("::ffff:192.168.1.1", "IPv4-mapped private"),
    ]

    for ip_str, desc in blocked_ips:
        ip_obj = ipaddress.ip_address(ip_str)
        allowed, reason, is_lab = validate_ip_address(ip_obj, allowed_lab_scopes=[])
        assert allowed is False, f"Expected {ip_str} ({desc}) to be blocked, but was allowed"
        assert reason is not None
        assert is_lab is False


def test_validate_ip_address_public_success():
    public_ips = [
        "93.184.216.34",        # example.com
        "8.8.8.8",               # Google DNS
        "1.1.1.1",               # Cloudflare DNS
        "2606:2800:220:1:248:1893:25c8:1946", # example.com IPv6
        "2001:4860:4860::8888",  # Google Public DNS IPv6
    ]
    for ip_str in public_ips:
        ip_obj = ipaddress.ip_address(ip_str)
        allowed, reason, is_lab = validate_ip_address(ip_obj, allowed_lab_scopes=[])
        assert allowed is True, f"Expected public IP {ip_str} to be allowed"
        assert reason is None
        assert is_lab is False


# ------------------------------------------------------------------------------
# 4. Lab-Scope Exception Unit Tests
# ------------------------------------------------------------------------------


def test_lab_scope_exceptions():
    lab_scopes = [
        "10.10.10.0/24",
        "192.168.50.100",
        "*.lab.internal",
        "isolated.local",
    ]

    # 1. Matching CIDR
    ip_in_lab = ipaddress.ip_address("10.10.10.55")
    allowed, reason, is_lab = validate_ip_address(ip_in_lab, allowed_lab_scopes=lab_scopes)
    assert allowed is True
    assert is_lab is True

    # 2. Non-matching private IP remains blocked
    ip_outside_lab = ipaddress.ip_address("10.20.20.1")
    allowed2, reason2, is_lab2 = validate_ip_address(ip_outside_lab, allowed_lab_scopes=lab_scopes)
    assert allowed2 is False
    assert is_lab2 is False

    # 3. Matching lab hostname
    assert matches_lab_scope("test.lab.internal", None, lab_scopes) is True
    assert matches_lab_scope("isolated.local", None, lab_scopes) is True
    assert matches_lab_scope("other.local", None, lab_scopes) is False


# ------------------------------------------------------------------------------
# 5. Full Pipeline & Pinned Target Contract Tests (with Mocked DNS)
# ------------------------------------------------------------------------------


@patch("backend.app.services.target_validation.resolve_target_dns")
def test_validate_target_syntax_and_ssrf_public_success(mock_dns):
    # Mock DNS resolution to public IP
    mock_dns.return_value = [
        ipaddress.ip_address("93.184.216.34"),
        ipaddress.ip_address("2606:2800:220:1:248:1893:25c8:1946"),
    ]

    target = TargetValidator.validate_target_syntax_and_ssrf("https://demo.example.com:443/assessment?v=1#tag")

    # Anti-DNS Rebinding Pinned Target Contract Checks
    assert isinstance(target, PinnedTarget)
    assert target.hostname == "demo.example.com"
    assert target.port == 443
    assert target.scheme == "https"
    assert target.path == "/assessment"
    assert target.normalized_url == "https://demo.example.com/assessment?v=1"
    assert target.resolved_ips == ["93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"]
    assert target.is_lab_scope is False


@patch("backend.app.services.target_validation.resolve_target_dns")
def test_validate_target_syntax_and_ssrf_blocks_private_dns_rebinding(mock_dns):
    # Target hostname looks innocent, but DNS resolves to 127.0.0.1 or 169.254.169.254
    mock_dns.return_value = [ipaddress.ip_address("127.0.0.1")]
    with pytest.raises(TargetValidationError) as exc:
        TargetValidator.validate_target_syntax_and_ssrf("https://rebind.attacker.com/")
    assert exc.value.validation_code == ValidationFailureCode.SSRF_BLOCKED.value

    # Resolves to AWS metadata
    mock_dns.return_value = [ipaddress.ip_address("169.254.169.254")]
    with pytest.raises(TargetValidationError) as exc2:
        TargetValidator.validate_target_syntax_and_ssrf("https://metadata.attacker.com/")
    assert exc2.value.validation_code == ValidationFailureCode.SSRF_BLOCKED.value

    # Multi-homed target where one IP is public but one IP is private
    mock_dns.return_value = [
        ipaddress.ip_address("93.184.216.34"),
        ipaddress.ip_address("10.0.0.1"),
    ]
    with pytest.raises(TargetValidationError) as exc3:
        TargetValidator.validate_target_syntax_and_ssrf("https://dual.attacker.com/")
    assert exc3.value.validation_code == ValidationFailureCode.SSRF_BLOCKED.value
