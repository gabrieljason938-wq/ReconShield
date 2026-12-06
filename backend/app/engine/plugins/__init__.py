"""
ReconShield Security Check Plugin Architecture.

Registered security checks:
 1. http_to_https_redirect  (HttpToHttpsRedirectPlugin)
 2. tls_certificate         (TlsCertificatePlugin)
 3. tls_protocol_support    (TlsProtocolPlugin)
 4. hsts_inspection         (HstsPlugin)
 5. mixed_content_indicator (MixedContentPlugin)
 6. security_headers        (SecurityHeadersPlugin)
 7. cookie_security         (CookieSecurityPlugin)
 8. information_disclosure  (InformationDisclosurePlugin)
 9. cors_check              (CorsCheckPlugin)
10. standard_files          (StandardFilesPlugin)
11. cache_and_listing       (CacheAndListingPlugin)
12. extended_service_discovery (ExtendedServiceDiscoveryPlugin)
"""

from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    extract_target_host,
    extract_target_port,
    resolve_target_url,
)
from backend.app.engine.plugins.cache_and_listing import CacheAndListingPlugin
from backend.app.engine.plugins.cookies import CookieSecurityPlugin
from backend.app.engine.plugins.cors_check import CorsCheckPlugin
from backend.app.engine.plugins.hsts import HstsPlugin
from backend.app.engine.plugins.http_redirect import HttpToHttpsRedirectPlugin
from backend.app.engine.plugins.information_disclosure import InformationDisclosurePlugin
from backend.app.engine.plugins.mixed_content import MixedContentPlugin
from backend.app.engine.plugins.registry import (
    PluginRegistry,
    get_plugin_registry,
    get_registered_plugins,
    register_plugin,
    run_registered_plugins,
)
from backend.app.engine.plugins.security_headers import SecurityHeadersPlugin
from backend.app.engine.plugins.service_discovery import ExtendedServiceDiscoveryPlugin
from backend.app.engine.plugins.standard_files import StandardFilesPlugin
from backend.app.engine.plugins.tls_certificate import TlsCertificatePlugin
from backend.app.engine.plugins.tls_protocol import TlsProtocolPlugin

# Auto-register default plugin suite into global registry
register_plugin(HttpToHttpsRedirectPlugin())
register_plugin(TlsCertificatePlugin())
register_plugin(TlsProtocolPlugin())
register_plugin(HstsPlugin())
register_plugin(MixedContentPlugin())
register_plugin(SecurityHeadersPlugin())
register_plugin(CookieSecurityPlugin())
register_plugin(InformationDisclosurePlugin())
register_plugin(CorsCheckPlugin())
register_plugin(StandardFilesPlugin())
register_plugin(CacheAndListingPlugin())
register_plugin(ExtendedServiceDiscoveryPlugin())

__all__ = [
    "BaseCheckPlugin",
    "CheckObservation",
    "FindingDraft",
    "extract_target_host",
    "extract_target_port",
    "resolve_target_url",
    "PluginRegistry",
    "get_plugin_registry",
    "register_plugin",
    "get_registered_plugins",
    "run_registered_plugins",
    "HttpToHttpsRedirectPlugin",
    "TlsCertificatePlugin",
    "TlsProtocolPlugin",
    "HstsPlugin",
    "MixedContentPlugin",
    "SecurityHeadersPlugin",
    "CookieSecurityPlugin",
    "InformationDisclosurePlugin",
    "CorsCheckPlugin",
    "StandardFilesPlugin",
    "CacheAndListingPlugin",
    "ExtendedServiceDiscoveryPlugin",
]
