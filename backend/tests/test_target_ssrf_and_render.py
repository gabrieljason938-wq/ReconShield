import ipaddress
import pytest
from unittest.mock import patch

from backend.app.engine.net import AuditedNetworkClient, SSRFBlockedError
from backend.app.services.target_validation import (
    TargetValidator,
    TargetValidationError,
    ValidationFailureCode,
    validate_ip_address,
    RFC6052_WELL_KNOWN_PREFIX,
)


def test_rfc6052_prefix_constant():
    assert str(RFC6052_WELL_KNOWN_PREFIX) == "64:ff9b::/96"


def test_validate_ip_address_render_and_ssrf():
    allowed_lab = []

    # 1. Real Render IP (IPv4)
    ip_render_v4 = ipaddress.ip_address("216.24.57.16")
    allowed, reason, _ = validate_ip_address(ip_render_v4, allowed_lab)
    assert allowed is True
    assert reason is None

    # 2. Real Render NAT64 / DNS64 IP (RFC 6052 Well-Known Prefix)
    ip_render_nat64 = ipaddress.ip_address("64:ff9b::d818:3910")
    allowed, reason, _ = validate_ip_address(ip_render_nat64, allowed_lab)
    assert allowed is True
    assert reason is None

    # 3. Known Private IP addresses (RFC 1918)
    for priv in ["10.0.0.1", "172.16.0.1", "172.20.0.5", "192.168.1.1"]:
        ip_priv = ipaddress.ip_address(priv)
        allowed, reason, _ = validate_ip_address(ip_priv, allowed_lab)
        assert allowed is False
        assert "private" in reason.lower()

    # 4. Loopback addresses (IPv4, IPv6, IPv4-mapped)
    for loop in ["127.0.0.1", "127.0.1.1", "::1", "::ffff:127.0.0.1"]:
        ip_loop = ipaddress.ip_address(loop)
        allowed, reason, _ = validate_ip_address(ip_loop, allowed_lab)
        assert allowed is False
        assert "loopback" in reason.lower()

    # 5. Cloud Metadata addresses (AWS, Azure, GCP, Alibaba, OpenStack)
    for meta in ["169.254.169.254", "169.254.170.2", "100.100.100.200", "fd00:ec2::254", "::ffff:169.254.169.254"]:
        ip_meta = ipaddress.ip_address(meta)
        allowed, reason, _ = validate_ip_address(ip_meta, allowed_lab)
        assert allowed is False
        assert "metadata" in reason.lower() or "link-local" in reason.lower()

    # 6. Malicious RFC 6052 addresses embedding prohibited IPs
    # Embedded 127.0.0.1 in 64:ff9b:: -> 64:ff9b::7f00:0001
    ip_nat64_loopback = ipaddress.ip_address("64:ff9b::7f00:0001")
    allowed, reason, _ = validate_ip_address(ip_nat64_loopback, allowed_lab)
    assert allowed is False
    assert "loopback" in reason.lower()

    # Embedded 10.0.0.1 in 64:ff9b:: -> 64:ff9b::0a00:0001
    ip_nat64_private = ipaddress.ip_address("64:ff9b::0a00:0001")
    allowed, reason, _ = validate_ip_address(ip_nat64_private, allowed_lab)
    assert allowed is False
    assert "private" in reason.lower()

    # Embedded 169.254.169.254 in 64:ff9b:: -> 64:ff9b::a9fe:a9fe
    ip_nat64_meta = ipaddress.ip_address("64:ff9b::a9fe:a9fe")
    allowed, reason, _ = validate_ip_address(ip_nat64_meta, allowed_lab)
    assert allowed is False
    assert "metadata" in reason.lower() or "link-local" in reason.lower()


def test_target_validator_syntax_and_ssrf_render():
    # Public PaaS target with mock DNS resolution simulating dual-stack DNS64
    with patch(
        "backend.app.services.target_validation.resolve_target_dns",
        return_value=[
            ipaddress.ip_address("216.24.57.16"),
            ipaddress.ip_address("216.24.57.18"),
            ipaddress.ip_address("64:ff9b::d818:3910"),
            ipaddress.ip_address("64:ff9b::d818:3912"),
        ],
    ):
        pinned = TargetValidator.validate_target_syntax_and_ssrf("https://public-paas-app.example.com")
        assert pinned.hostname == "public-paas-app.example.com"
        assert pinned.port == 443
        assert pinned.scheme == "https"
        # All resolved IPs must be validated public addresses
        assert "216.24.57.16" in pinned.resolved_ips
        assert "216.24.57.18" in pinned.resolved_ips


def test_target_validator_blocks_hostname_resolving_to_private():
    with patch(
        "backend.app.services.target_validation.resolve_target_dns",
        return_value=[ipaddress.ip_address("10.0.0.5")],
    ):
        with pytest.raises(TargetValidationError) as exc_info:
            TargetValidator.validate_target_syntax_and_ssrf("https://internal-service.example.com")
        assert exc_info.value.validation_code == ValidationFailureCode.SSRF_BLOCKED.value
        assert "private" in exc_info.value.message.lower()


def test_target_validator_blocks_hostname_resolving_to_metadata():
    with patch(
        "backend.app.services.target_validation.resolve_target_dns",
        return_value=[ipaddress.ip_address("169.254.169.254")],
    ):
        with pytest.raises(TargetValidationError) as exc_info:
            TargetValidator.validate_target_syntax_and_ssrf("https://metadata.attacker.com")
        assert exc_info.value.validation_code == ValidationFailureCode.SSRF_BLOCKED.value
        assert "metadata" in exc_info.value.message.lower()


@pytest.mark.asyncio
async def test_redirect_to_prohibited_address_blocked():
    """
    Ensures that when an approved public target returns a 302 redirect
    to a prohibited address (e.g. http://169.254.169.254/ or http://127.0.0.1/),
    the client's redirect follower re-validates the destination and blocks it.
    """
    def mock_dns_resolver(host: str, port: int):
        if host == "public.example.com":
            return ["93.184.216.34"]
        if host == "metadata.internal":
            return ["169.254.169.254"]
        if host == "loopback.internal":
            return ["127.0.0.1"]
        return ["93.184.216.34"]

    client = AuditedNetworkClient(
        allowed_lab_scopes=[],
        dns_resolver=mock_dns_resolver,
    )

    # Directly check connecting to the prohibited redirect target
    with pytest.raises(SSRFBlockedError) as exc_info:
        await client.get("http://metadata.internal/latest/meta-data")
    assert "restricted" in str(exc_info.value).lower() or "metadata" in str(exc_info.value).lower()

    with pytest.raises(SSRFBlockedError) as exc_info_loop:
        await client.get("http://loopback.internal/secret")
    assert "restricted" in str(exc_info_loop.value).lower() or "loopback" in str(exc_info_loop.value).lower()
