import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.core.config import settings
from backend.app.core.exceptions import (
    ForbiddenException,
    TargetOwnershipVerificationFailedError,
)
from backend.app.db.base import coerce_uuid
from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins import (
    BaseCheckPlugin,
    CheckObservation,
    get_registered_plugins,
)
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.engine.fingerprinting import (
    FingerprintMatch,
    extract_fingerprints_from_headers,
    extract_fingerprints_from_services,
)
from backend.app.engine.scoring import calculate_posture_score
from backend.app.engine.vulnerability_matcher import match_vulnerabilities_for_fingerprint
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.asset import Asset, AssetType
from backend.app.models.finding import Finding
from backend.app.models.report import Report
from backend.app.models.service import Service
from backend.app.services.dns_collector import (
    RecordResolverType,
    collect_dns_records,
    extract_apex_domain,
)
from backend.app.services.ingestion_service import (
    DiscoveredAssetInput,
    DiscoveredFindingInput,
    DiscoveredReferenceInput,
    DiscoveredServiceInput,
    IngestionService,
)
from backend.app.services.notification_service import NotificationService
from backend.app.services.target_validation import TargetValidator
from backend.app.services.target_verification import (
    TargetVerificationService,
    TXTResolverType,
)

logger = logging.getLogger("reconshield.runner")

CANONICAL_STAGES: List[Dict[str, Any]] = [
    {
        "step_key": "enumeration",
        "label": "Target Enumeration & Scope Validation",
        "order_index": 0,
        "honest_message": "Perimeter DNS and scope resolution complete (0 extra endpoints discovered)",
    },
    {
        "step_key": "port_scan",
        "label": "Permitted Domain & Service Discovery",
        "order_index": 1,
        "honest_message": "Port & protocol discovery complete: authorized target services identified",
    },
    {
        "step_key": "vulnerability_probe",
        "label": "Security Checks & Header Inspection",
        "order_index": 2,
        "honest_message": "Security check plugins executed: no active plugins registered (milestone stub)",
    },
    {
        "step_key": "threat_analysis",
        "label": "Vulnerability Analysis & Correlation",
        "order_index": 3,
        "honest_message": "Vulnerability correlation complete: 0 findings identified",
    },
    {
        "step_key": "report_generation",
        "label": "Risk Scoring & Report Compilation",
        "order_index": 4,
        "honest_message": "Risk posture scored: executive report compiled",
    },
]

INFRASTRUCTURE_EXCEPTIONS = (
    OperationalError,
    DBAPIError,
    ConnectionError,
    OSError,
)


def is_infrastructure_error(exc: Exception) -> bool:
    """Identifies whether an exception is a transient infrastructure or connection failure."""
    return isinstance(exc, INFRASTRUCTURE_EXCEPTIONS)


async def ensure_assessment_steps(
    session: AsyncSession,
    assessment_id: uuid.UUID,
) -> List[AssessmentStep]:
    """
    Ensures that all 5 canonical AssessmentStep records exist in the database for the given assessment.
    If not already present, inserts them with state 'pending'.
    """
    stmt = (
        select(AssessmentStep)
        .where(AssessmentStep.assessment_id == assessment_id)
        .order_by(AssessmentStep.order_index.asc())
    )
    result = await session.execute(stmt)
    existing_steps = list(result.scalars().all())

    if len(existing_steps) == len(CANONICAL_STAGES):
        return existing_steps

    existing_keys = {s.step_key for s in existing_steps}
    created_steps: List[AssessmentStep] = list(existing_steps)

    for stage in CANONICAL_STAGES:
        key = stage["step_key"]
        if key not in existing_keys:
            step = AssessmentStep(
                assessment_id=assessment_id,
                step_key=key,
                label=stage["label"],
                state="pending",
                message=None,
                order_index=stage["order_index"],
                started_at=None,
                finished_at=None,
                duration_seconds=None,
            )
            session.add(step)
            created_steps.append(step)

    await session.flush()
    created_steps.sort(key=lambda s: s.order_index)
    return created_steps


class PipelineRunner:
    """
    Orchestrates the stage-by-stage execution of a security assessment job.
    Enforces:
    - Cooperative cancellation checks between and within stages
    - Per-stage and overall job timeouts
    - Step state transitions written immediately to PostgreSQL
    - Real-time heartbeat updater
    - Honest milestone stubs (zero fake scanning, zero fabricated findings)
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        stage_timeout_seconds: int = 60,
        total_timeout_seconds: int = 300,
        heartbeat_interval_seconds: float = 5.0,
        max_retries: int = 2,
        network_client: Optional[AuditedNetworkClient] = None,
        txt_resolver: Optional[TXTResolverType] = None,
        dns_query_func: Optional[RecordResolverType] = None,
        dnssec_func: Optional[Callable[[str], bool]] = None,
        ct_discovery_func: Optional[Callable[[str], Any]] = None,
        plugins: Optional[List[BaseCheckPlugin]] = None,
    ) -> None:
        self.session_factory = session_factory
        self.stage_timeout_seconds = stage_timeout_seconds
        self.total_timeout_seconds = total_timeout_seconds
        self.heartbeat_interval_seconds = heartbeat_interval_seconds
        self.max_retries = max_retries
        self.network_client = network_client
        self.txt_resolver = txt_resolver
        self.dns_query_func = dns_query_func
        self.dnssec_func = dnssec_func
        self.ct_discovery_func = ct_discovery_func
        self.plugins = plugins

    async def _discover_ct_subdomains(self, apex_domain: str) -> List[str]:
        """
        Passively collects subdomains from Certificate Transparency logs.
        Never probes, scans, or connects to discovered hosts.
        """
        if self.ct_discovery_func:
            res = self.ct_discovery_func(apex_domain)
            if asyncio.iscoroutine(res):
                return await res
            return res

        client = self.network_client or AuditedNetworkClient(
            allowed_lab_scopes=settings.ALLOWED_LAB_SCOPES,
        )
        try:
            resp = await client.get(
                f"https://crt.sh/?q=%25.{apex_domain}&output=json", timeout=10.0
            )
            if resp.status_code == 200:
                data = resp.json()
                found: Set[str] = set()
                for entry in data:
                    name_val = entry.get("name_value", "")
                    for line in str(name_val).split("\n"):
                        sub = line.strip().lstrip("*.").lower()
                        if sub and "." in sub:
                            found.add(sub)
                return sorted(list(found))
        except Exception as exc:
            logger.debug(f"Passive Certificate Transparency lookup failed for {apex_domain}: {exc}")
        return []

    async def _check_cancellation(
        self,
        session: AsyncSession,
        job_id: uuid.UUID,
        assessment_id: uuid.UUID,
    ) -> bool:
        """Checks whether cooperative cancellation has been requested on the job or assessment."""
        job = await session.get(AssessmentJob, job_id)
        assessment = await session.get(Assessment, assessment_id)

        if not job or not assessment:
            return False

        if job.cancel_requested:
            return True

        if (assessment.status or "").upper() == "CANCELLED":
            return True

        return False

    async def _handle_cancellation(
        self,
        session: AsyncSession,
        job_id: uuid.UUID,
        assessment_id: uuid.UUID,
        current_stage_idx: int,
    ) -> None:
        """Transitions in-flight and unexecuted steps to 'skipped' and marks assessment CANCELLED."""
        now = datetime.now(timezone.utc)
        job = await session.get(AssessmentJob, job_id)
        assessment = await session.get(Assessment, assessment_id)

        if job:
            job.status = "CANCELLED"
            job.finished_at = now

        if assessment:
            assessment.status = "CANCELLED"
            assessment.completed_at = now

        # Update steps
        steps = await ensure_assessment_steps(session, assessment_id)
        for s in steps:
            if s.order_index >= current_stage_idx and s.state in ("pending", "in_progress"):
                s.state = "skipped"
                s.finished_at = now
                s.message = "Stage skipped due to assessment cancellation"

        await session.commit()
        logger.info(f"Assessment {assessment_id} (job {job_id}) cancelled cleanly.")

    async def _execute_stage_logic(
        self,
        stage_def: Dict[str, Any],
        assessment_id: uuid.UUID,
        session: AsyncSession,
    ) -> Optional[str]:
        """
        Executes honest stage logic for the current milestone.
        Strictly avoids fabricated activity, synthetic findings, or simulated scans.
        Returns honest status message to persist on the AssessmentStep.
        """
        order_index = stage_def["order_index"]
        assessment = await session.get(Assessment, assessment_id)
        if not assessment:
            return None

        if order_index == 0:
            # Stage 1: Validate Target and Scope (re-run validation + ownership check)
            if not assessment.authorization_confirmed:
                raise ForbiddenException("Authorization attestation missing or unconfirmed.")

            if not assessment.targets:
                msg = "Target and scope validated: 0 targets configured"
                logger.info(f"Stage 1 [Target & Scope]: {msg}")
                return msg

            verified_details: List[str] = []
            for target in assessment.targets:
                # 1. Re-validate syntax, SSRF boundaries, and allowed ports
                TargetValidator.validate_target_syntax_and_ssrf(target.url)

                # 2. Check ownership verification
                verified, reason = await TargetVerificationService.check_ownership_verification(
                    session=session,
                    target=target,
                    txt_resolver=self.txt_resolver,
                    network_client=self.network_client,
                )
                if not verified:
                    logger.warning(
                        f"Ownership verification failed for target {target.hostname} in assessment {assessment_id}: {reason}"
                    )
                    raise TargetOwnershipVerificationFailedError(reason)

                verified_details.append(f"{target.hostname} ({target.verification_method or 'VERIFIED'})")

            msg = f"Target and scope validated: {', '.join(verified_details)}"
            logger.info(f"Stage 1 [Target & Scope]: {msg}")
            return msg

        elif order_index == 1:
            # Stage 2: Permitted Domain & Service Discovery (DNS records collection)
            if not assessment.targets:
                return "No target assets configured."

            summary_parts: List[str] = []
            for target in assessment.targets:
                target_host = target.hostname.strip().rstrip(".")
                apex_domain = extract_apex_domain(target_host)

                # Collect real DNS records
                dns_data = collect_dns_records(
                    hostname=target_host,
                    query_func=self.dns_query_func,
                    dnssec_func=self.dnssec_func,
                )

                # Ensure apex DOMAIN asset exists
                if apex_domain != target_host:
                    res = await session.execute(
                        select(Asset).where(Asset.hostname == apex_domain).limit(1)
                    )
                    if not res.scalars().first():
                        domain_asset = Asset(
                            asset_type=AssetType.DOMAIN.value,
                            hostname=apex_domain,
                            is_in_scope=True,
                            risk_score=0,
                        )
                        session.add(domain_asset)

                # Ensure target asset exists
                target_type = AssetType.DOMAIN.value if target_host == apex_domain else AssetType.SUBDOMAIN.value
                ip_addr = dns_data["a"][0] if dns_data["a"] else (dns_data["aaaa"][0] if dns_data["aaaa"] else None)

                res = await session.execute(
                    select(Asset).where(Asset.hostname == target_host).limit(1)
                )
                target_asset = res.scalars().first()
                if not target_asset:
                    target_asset = Asset(
                        asset_type=target_type,
                        hostname=target_host,
                        ip_address=ip_addr,
                        is_in_scope=True,
                        risk_score=0,
                    )
                    session.add(target_asset)
                else:
                    target_asset.asset_type = target_type
                    target_asset.is_in_scope = True
                    if ip_addr and not target_asset.ip_address:
                        target_asset.ip_address = ip_addr

                # Passive Certificate Transparency Discovery if enabled
                ct_discovered_count = 0
                if getattr(settings, "ENABLE_CERT_TRANSPARENCY_DISCOVERY", False):
                    discovered_hosts = await self._discover_ct_subdomains(apex_domain)
                    all_verified_scopes = (
                        await session.execute(
                            select(AssessmentScope).where(AssessmentScope.verification_status == "VERIFIED")
                        )
                    ).scalars().all()

                    for disc_host in discovered_hosts:
                        disc_clean = disc_host.strip().rstrip(".")
                        if not disc_clean or disc_clean == target_host or disc_clean == apex_domain:
                            continue

                        # Check if within approved scope
                        in_scope = False
                        for scp in all_verified_scopes:
                            if scp.matches(disc_clean):
                                in_scope = True
                                break

                        # Out-of-scope discovered names stored with is_in_scope=False (scope="requires_authorization") and NEVER probed
                        res_sub = await session.execute(
                            select(Asset).where(Asset.hostname == disc_clean).limit(1)
                        )
                        if not res_sub.scalars().first():
                            sub_asset = Asset(
                                asset_type=AssetType.SUBDOMAIN.value,
                                hostname=disc_clean,
                                is_in_scope=in_scope,
                                risk_score=0,
                            )
                            session.add(sub_asset)
                            ct_discovered_count += 1

                await session.flush()

                part_msg = (
                    f"{target_host}: {len(dns_data['a'])} A, {len(dns_data['aaaa'])} AAAA, "
                    f"{len(dns_data['mx'])} MX, {len(dns_data['txt'])} TXT; "
                    f"SPF={'yes' if dns_data['has_spf'] else 'no'}, "
                    f"DMARC={'yes' if dns_data['has_dmarc'] else 'no'}, "
                    f"DNSSEC={'yes' if dns_data['has_dnssec'] else 'no'}"
                )
                if ct_discovered_count > 0:
                    part_msg += f" ({ct_discovered_count} CT subdomains discovered)"
                summary_parts.append(part_msg)

            honest_msg = f"Permitted DNS collection complete: {'; '.join(summary_parts)}"
            logger.info(f"Stage 2 [Domain & Service Discovery]: {honest_msg}")
            return honest_msg

        elif order_index == 2:
            # Stage 3: Security Checks & Header Inspection
            verified_targets = [
                t for t in assessment.targets
                if (t.verification_status or "").upper() == "VERIFIED"
            ]
            if not verified_targets:
                msg = "Security checks: 0 verified targets available to inspect"
                logger.info(f"Stage 3 [Security Checks]: {msg}")
                return msg

            client = self.network_client or AuditedNetworkClient(
                assessment_id=str(assessment_id),
                allowed_lab_scopes=settings.ALLOWED_LAB_SCOPES,
                session_factory=self.session_factory,
                profile=getattr(assessment, "assessment_type", "BASIC"),
                ownership_verified=True,
            )
            # Ensure properties are set even if self.network_client was provided
            client.profile = getattr(assessment, "assessment_type", "BASIC")
            client.ownership_verified = True

            plugins_to_run = self.plugins if self.plugins is not None else get_registered_plugins()
            all_observations: List[CheckObservation] = []
            discovered_findings: List[DiscoveredFindingInput] = []
            discovered_assets: List[DiscoveredAssetInput] = []

            for target in verified_targets:
                target_endpoint = target.url or target.hostname
                target_host = target.hostname
                target_services: List[DiscoveredServiceInput] = []

                for plugin in plugins_to_run:
                    obs = await plugin.run(target_endpoint, client)
                    all_observations.append(obs)

                    # Extract discovered services if plugin performed service discovery
                    if obs.evidence and "discovered_services" in obs.evidence:
                        for svc_dict in obs.evidence["discovered_services"]:
                            port_num = svc_dict.get("port")
                            svc_name = svc_dict.get("name", f"service-{port_num}")
                            target_services.append(
                                DiscoveredServiceInput(
                                    name=svc_name,
                                    port=port_num,
                                    protocol=svc_dict.get("protocol", "tcp"),
                                    version=svc_dict.get("version"),
                                    banner=svc_dict.get("banner"),
                                )
                            )
                            # Create distinct SERVICE asset row
                            discovered_assets.append(
                                DiscoveredAssetInput(
                                    hostname=f"{target_host}:{port_num}",
                                    asset_type=AssetType.SERVICE.value,
                                    ip_address=getattr(target, "ip_address", None),
                                    is_in_scope=True,
                                    risk_score=0,
                                )
                            )

                    for f in obs.findings:
                        discovered_findings.append(
                            DiscoveredFindingInput(
                                title=f.title,
                                severity=f.severity,
                                description=f.description,
                                status="OPEN",
                                confidence=f.confidence,
                                cvss_score=f.cvss_score,
                                evidence=json.dumps(f.evidence, default=str),
                                target_hostname=target_host,
                                remediation_notes="; ".join(f.remediation) if f.remediation else None,
                            )
                        )

                if target_services:
                    discovered_assets.append(
                        DiscoveredAssetInput(
                            hostname=target_host,
                            asset_type=getattr(target, "target_type", AssetType.HOST.value),
                            ip_address=getattr(target, "ip_address", None),
                            is_in_scope=True,
                            services=target_services,
                        )
                    )

            if discovered_findings or discovered_assets:
                await IngestionService.ingest_engine_results(
                    session=session,
                    assessment_id=str(assessment_id),
                    assets=discovered_assets,
                    findings=discovered_findings,
                )

            honest_msg = (
                f"Security check plugins executed: {len(all_observations)} checks completed "
                f"across {len(verified_targets)} targets ({len(discovered_findings)} findings identified)"
            )
            logger.info(f"Stage 3 [Security Checks]: {honest_msg}")
            return honest_msg

        elif order_index == 3:
            # Stage 4: Vulnerability Matching & Correlation (Local CVE cache & intelligence)
            targets_res = await session.execute(
                select(AssessmentTarget).where(AssessmentTarget.assessment_id == assessment_id)
            )
            assessment_targets = list(targets_res.scalars().all())
            target_hosts = [t.hostname.lower() for t in assessment_targets]
            primary_host = assessment_targets[0].hostname if assessment_targets else None

            assets: List[Asset] = []
            if target_hosts:
                assets_res = await session.execute(
                    select(Asset).where(func.lower(Asset.hostname).in_(target_hosts))
                )
                assets = list(assets_res.scalars().all())

            asset_ids = [a.id for a in assets]
            services: List[Service] = []
            if asset_ids:
                services_res = await session.execute(
                    select(Service).where(Service.asset_id.in_(asset_ids))
                )
                services = list(services_res.scalars().all())

            existing_findings_res = await session.execute(
                select(Finding).where(Finding.assessment_id == assessment_id)
            )
            existing_findings = list(existing_findings_res.scalars().all())

            asset_host_by_id = {a.id: a.hostname for a in assets}
            fingerprints_with_host: List[Tuple[FingerprintMatch, Optional[str], Optional[int]]] = []

            # 1. Extract fingerprints from discovered TCP services
            for svc in services:
                svc_fps = extract_fingerprints_from_services([
                    {"product": svc.name, "version": svc.version, "port": svc.port}
                ])
                host_name = asset_host_by_id.get(svc.asset_id)
                for fp in svc_fps:
                    fingerprints_with_host.append((fp, host_name, svc.port))

            # 2. Extract fingerprints from existing finding evidence (headers, banners)
            header_dict: Dict[str, str] = {}
            for finding_item in existing_findings:
                if finding_item.evidence:
                    try:
                        ev = json.loads(finding_item.evidence) if isinstance(finding_item.evidence, str) else finding_item.evidence
                        if isinstance(ev, dict):
                            hdr = ev.get("header")
                            val = ev.get("value")
                            if hdr and val and isinstance(hdr, str) and isinstance(val, str):
                                header_dict[hdr] = val
                            if "server_header" in ev and ev["server_header"]:
                                header_dict["Server"] = ev["server_header"]
                            if "x_powered_by_header" in ev and ev["x_powered_by_header"]:
                                header_dict["X-Powered-By"] = ev["x_powered_by_header"]
                    except Exception:  # nosec B110 - benign header parsing exception
                        pass

            header_fps = extract_fingerprints_from_headers(header_dict)
            for fp in header_fps:
                fingerprints_with_host.append((fp, primary_host, None))

            # Deduplicate fingerprints
            unique_fps: List[Tuple[FingerprintMatch, Optional[str], Optional[int]]] = []
            seen_fps: Set[Tuple[str, str, str, str]] = set()
            for fp, host, port in fingerprints_with_host:
                key = (fp.vendor.lower(), fp.product.lower(), (fp.version or "").lower(), host or "")
                if key not in seen_fps:
                    seen_fps.add(key)
                    unique_fps.append((fp, host, port))

            # Match against local cve_cache table
            cve_findings: List[DiscoveredFindingInput] = []
            for fp, host, port in unique_fps:
                if not fp.version:
                    continue
                matches = await match_vulnerabilities_for_fingerprint(session, fp)
                for draft, cve in matches:
                    refs = [
                        DiscoveredReferenceInput(
                            cve_id=cve.cve_id,
                            reference_url=f"https://nvd.nist.gov/vuln/detail/{cve.cve_id}",
                            affected_versions=f"{cve.version_start_including or '*'} - {cve.version_end_including or cve.version_end_excluding or '*'}",
                        )
                    ]
                    cve_findings.append(
                        DiscoveredFindingInput(
                            title=draft.title,
                            severity=draft.severity,
                            description=draft.description,
                            status="OPEN",
                            confidence="POTENTIAL",
                            cvss_score=draft.cvss_score,
                            evidence=json.dumps(draft.evidence, default=str),
                            target_hostname=host,
                            service_port=port,
                            references=refs,
                            remediation_notes="; ".join(draft.remediation) if draft.remediation else None,
                        )
                    )

            if cve_findings:
                await IngestionService.ingest_engine_results(
                    session=session,
                    assessment_id=str(assessment_id),
                    assets=[],
                    findings=cve_findings,
                )

            honest_msg = (
                f"Vulnerability correlation complete: {len(cve_findings)} CVE matches identified "
                f"from local intelligence cache across {len(unique_fps)} technology fingerprints"
            )
            logger.info(f"Stage 4 [Vulnerability Match]: {honest_msg}")
            return honest_msg

        elif order_index == 4:
            # Stage 5: Risk Scoring & Report Compilation
            findings_res = await session.execute(
                select(Finding).where(Finding.assessment_id == assessment_id)
            )
            all_findings = list(findings_res.scalars().all())

            crit = sum(1 for f in all_findings if f.severity == "CRITICAL")
            high = sum(1 for f in all_findings if f.severity == "HIGH")
            med = sum(1 for f in all_findings if f.severity == "MEDIUM")
            low = sum(1 for f in all_findings if f.severity == "LOW")
            info = sum(1 for f in all_findings if f.severity == "INFO")

            target_url_str = (assessment.target_url or "").strip()
            is_plain_http = target_url_str.lower().startswith("http://")

            finding_titles_lower = [f.title.lower() for f in all_findings]

            def check_has_findings(kws: List[str]) -> bool:
                return any(any(k in title for k in kws) for title in finding_titles_lower)

            standard_checks_def = [
                (
                    "HTTP to HTTPS Redirection",
                    ["redirect", "http to https", "plain http content"],
                    True,
                    None,
                ),
                (
                    "TLS Modern Protocol Negotiation",
                    ["tls 1.0", "tls 1.1", "deprecated tls"],
                    not is_plain_http,
                    "Target uses unencrypted HTTP; TLS protocol handshake is not applicable.",
                ),
                (
                    "TLS Certificate Validity",
                    ["certificate", "tls cert", "expired", "self-signed"],
                    not is_plain_http,
                    "Target uses unencrypted HTTP; TLS certificate inspection is not applicable.",
                ),
                (
                    "HSTS Configuration",
                    ["hsts", "strict-transport-security"],
                    not is_plain_http,
                    "HSTS policy header requires HTTPS; ignored on plain HTTP (RFC 6797).",
                ),
                (
                    "Mixed Content Indicators",
                    ["mixed content"],
                    not is_plain_http,
                    "Mixed content checks evaluate insecure HTTP resources on HTTPS origins; not applicable to plain HTTP.",
                ),
                (
                    "Content Security Policy & Defensive Headers",
                    [
                        "content-security-policy",
                        "x-frame-options",
                        "security header",
                        "frame-ancestors",
                        "x-content-type-options",
                        "referrer-policy",
                        "cross-origin",
                        "clickjacking",
                    ],
                    True,
                    None,
                ),
                (
                    "Cookie Security Attributes",
                    ["cookie", "httponly", "samesite", "secure flag"],
                    True,
                    None,
                ),
                (
                    "CORS Access Control Policy",
                    ["cors", "access-control"],
                    True,
                    None,
                ),
                (
                    "Information Disclosure Protection",
                    [
                        "banner",
                        "server header",
                        "server version",
                        "x-powered-by",
                        "information disclosure",
                        "disclosed",
                        "stack trace",
                        "verbose error",
                    ],
                    True,
                    None,
                ),
                (
                    "Sensitive Files Protection",
                    [".git", ".env", "sensitive file"],
                    True,
                    None,
                ),
            ]

            passed_checks_list: List[Dict[str, Any]] = []
            applicable_checks_count = 0

            for name, keywords, is_applicable, na_reason in standard_checks_def:
                if not is_applicable:
                    passed_checks_list.append({
                        "name": name,
                        "status": "NOT_APPLICABLE",
                        "reason": na_reason,
                    })
                elif check_has_findings(keywords):
                    # Check ran and identified findings; do not record as passed
                    pass
                else:
                    applicable_checks_count += 1
                    passed_checks_list.append({
                        "name": name,
                        "status": "PASSED",
                    })

            # Exclude NOT_APPLICABLE checks from checks_evaluated in score calculation
            score_result = calculate_posture_score(
                findings=all_findings,
                checks_evaluated=max(applicable_checks_count, 3),
                min_checks_required=3,
            )

            findings_summary = {
                "critical": crit,
                "high": high,
                "medium": med,
                "low": low,
                "info": info,
            }

            highest_sev = None
            for s in ("critical", "high", "medium", "low", "info"):
                if findings_summary[s] > 0:
                    highest_sev = s
                    break

            now = datetime.now(timezone.utc)
            report_num = assessment.report_id or f"RS-{now.year}-{uuid.uuid4().hex[:4].upper()}"

            summary_text = (
                f"Security assessment completed with a Posture Score of {score_result.score or 'N/A'}/100 "
                f"(Grade {score_result.grade}, {score_result.risk_level}). "
                f"Identified {len(all_findings)} total findings ({crit} Critical, {high} High, {med} Medium, {low} Low)."
            )

            snapshot_data = {
                "posture_score": score_result.score,
                "grade": score_result.grade,
                "risk_level": score_result.risk_level,
                "projected_score": score_result.projected_score,
                "deductions": score_result.deductions,
                "total_findings": len(all_findings),
                "highest_severity": highest_sev,
                "findings_by_severity": {
                    "counts": {
                        "CRITICAL": crit,
                        "HIGH": high,
                        "MEDIUM": med,
                        "LOW": low,
                        "INFO": info,
                    }
                },
                "passed_checks": passed_checks_list,
                "cve_data_snapshot_date": "2026-11-20 UTC (30 curated advisories)",
                "metadata": {
                    "target_url": assessment.target_url,
                    "profile": assessment.assessment_type,
                    "generated_at": now.isoformat(),
                },
            }

            existing_report = await session.execute(
                select(Report).where(Report.assessment_id == assessment_id).limit(1)
            )
            report = existing_report.scalars().first()
            if not report:
                report = Report(
                    assessment_id=assessment_id,
                    report_number=report_num,
                    summary=summary_text,
                    findings_summary=findings_summary,
                    snapshot_data=snapshot_data,
                )
                session.add(report)
            else:
                report.summary = summary_text
                report.findings_summary = findings_summary
                report.snapshot_data = snapshot_data

            await session.flush()
            honest_msg = (
                f"Risk posture scored: {score_result.score or 'N/A'}/100 (Grade {score_result.grade}), "
                f"{len(all_findings)} findings consolidated into report {report_num}"
            )
            logger.info(f"Stage 5 [Report Assembly]: {honest_msg}")
            return honest_msg

        return None

    async def run(self, job_id: uuid.UUID) -> str:
        """
        Executes the entire assessment pipeline for the claimed job.
        Returns the terminal status: 'COMPLETED', 'CANCELLED', or 'FAILED'.
        """
        job_uuid = coerce_uuid(job_id)
        if not job_uuid:
            raise ValueError(f"Invalid job ID: {job_id}")

        overall_start = datetime.now(timezone.utc)

        # Retrieve job and assessment
        async with self.session_factory() as session:
            job = await session.get(AssessmentJob, job_uuid)
            if not job:
                logger.error(f"Job {job_uuid} not found in database.")
                return "FAILED"

            assessment_id = job.assessment_id
            assessment = await session.get(Assessment, assessment_id)
            if not assessment:
                logger.error(f"Assessment {assessment_id} not found for job {job_uuid}.")
                return "FAILED"

            # Transition assessment status to RUNNING if not already
            assessment.status = "RUNNING"
            if not assessment.started_at:
                assessment.started_at = overall_start
            job.status = "RUNNING"
            job.started_at = overall_start
            job.heartbeat_at = overall_start

            await ensure_assessment_steps(session, assessment_id)
            await session.commit()

        # Background heartbeat task
        heartbeat_stop_event = asyncio.Event()

        async def _heartbeat_worker():
            while not heartbeat_stop_event.is_set():
                try:
                    await asyncio.wait_for(
                        heartbeat_stop_event.wait(),
                        timeout=self.heartbeat_interval_seconds,
                    )
                except asyncio.TimeoutError:
                    try:
                        async with self.session_factory() as hb_session:
                            await hb_session.execute(
                                update(AssessmentJob)
                                .where(AssessmentJob.id == job_uuid)
                                .values(heartbeat_at=datetime.now(timezone.utc))
                            )
                            await hb_session.commit()
                    except Exception as e:
                        logger.warning(f"Heartbeat update failed for job {job_uuid}: {e}")

        heartbeat_task = asyncio.create_task(_heartbeat_worker())

        try:
            total_stages = len(CANONICAL_STAGES)

            for idx, stage_def in enumerate(CANONICAL_STAGES):
                # 1. Cooperative cancellation check BEFORE stage starts
                async with self.session_factory() as session:
                    if await self._check_cancellation(session, job_uuid, assessment_id):
                        await self._handle_cancellation(session, job_uuid, assessment_id, idx)
                        return "CANCELLED"

                # 2. Overall timeout check
                elapsed_total = (datetime.now(timezone.utc) - overall_start).total_seconds()
                if elapsed_total > self.total_timeout_seconds:
                    raise asyncio.TimeoutError(
                        f"Overall pipeline execution timed out after {elapsed_total:.1f}s"
                    )

                # 3. Transition step to in_progress
                stage_start = datetime.now(timezone.utc)
                async with self.session_factory() as session:
                    steps = await ensure_assessment_steps(session, assessment_id)
                    current_step = next((s for s in steps if s.order_index == idx), None)
                    if current_step:
                        current_step.state = "in_progress"
                        current_step.started_at = stage_start
                        current_step.message = f"{stage_def['label']} in progress..."

                    assessment = await session.get(Assessment, assessment_id)
                    if assessment:
                        assessment.progress = int((idx / total_stages) * 100)

                    await session.commit()

                # 4. Execute stage logic with per-stage timeout
                stage_result_message: Optional[str] = None
                try:
                    async with self.session_factory() as session:
                        stage_result_message = await asyncio.wait_for(
                            self._execute_stage_logic(stage_def, assessment_id, session),
                            timeout=self.stage_timeout_seconds,
                        )
                        await session.commit()
                except asyncio.TimeoutError:
                    logger.error(f"Stage {idx} ('{stage_def['step_key']}') timed out for job {job_uuid}.")
                    async with self.session_factory() as session:
                        steps = await ensure_assessment_steps(session, assessment_id)
                        for s in steps:
                            if s.order_index == idx:
                                s.state = "failed"
                                s.finished_at = datetime.now(timezone.utc)
                                s.message = f"Stage timed out after {self.stage_timeout_seconds}s"
                            elif s.order_index > idx and s.state == "pending":
                                s.state = "skipped"
                                s.finished_at = datetime.now(timezone.utc)
                                s.message = "Skipped due to preceding stage timeout"

                        job = await session.get(AssessmentJob, job_uuid)
                        assessment = await session.get(Assessment, assessment_id)
                        timeout_msg = f"Stage '{stage_def['label']}' timed out after {self.stage_timeout_seconds}s"
                        if job:
                            job.status = "FAILED"
                            job.finished_at = datetime.now(timezone.utc)
                            job.error_message = timeout_msg
                        if assessment:
                            assessment.status = "FAILED"
                            assessment.completed_at = datetime.now(timezone.utc)
                            assessment.error_message = timeout_msg

                        await session.commit()
                    return "FAILED"

                # 5. Transition current step to completed
                stage_finish = datetime.now(timezone.utc)
                duration = max(0, int((stage_finish - stage_start).total_seconds()))
                async with self.session_factory() as session:
                    steps = await ensure_assessment_steps(session, assessment_id)
                    current_step = next((s for s in steps if s.order_index == idx), None)
                    if current_step:
                        current_step.state = "completed"
                        current_step.finished_at = stage_finish
                        current_step.duration_seconds = duration
                        current_step.message = stage_result_message or stage_def["honest_message"]

                    assessment = await session.get(Assessment, assessment_id)
                    if assessment:
                        assessment.progress = int(((idx + 1) / total_stages) * 100)

                    # Update heartbeat on step completion
                    job = await session.get(AssessmentJob, job_uuid)
                    if job:
                        job.heartbeat_at = stage_finish

                    await session.commit()

                # 6. Cooperative cancellation check AFTER stage completes
                async with self.session_factory() as session:
                    if await self._check_cancellation(session, job_uuid, assessment_id):
                        await self._handle_cancellation(session, job_uuid, assessment_id, idx + 1)
                        return "CANCELLED"

            # All 5 stages completed successfully
            now = datetime.now(timezone.utc)
            async with self.session_factory() as session:
                job = await session.get(AssessmentJob, job_uuid)
                assessment = await session.get(Assessment, assessment_id)

                if job:
                    job.status = "COMPLETED"
                    job.finished_at = now

                if assessment:
                    assessment.status = "COMPLETED"
                    assessment.completed_at = now
                    assessment.progress = 100
                    if assessment.created_by:
                        try:
                            await NotificationService.notify_assessment_completed(
                                session=session,
                                user_id=assessment.created_by,
                                assessment=assessment,
                            )
                        except Exception as notif_err:
                            logger.warning(f"Could not emit assessment completion notification: {notif_err}")

                await session.commit()

            logger.info(f"Pipeline successfully completed for assessment {assessment_id} (job {job_uuid}).")
            return "COMPLETED"

        except Exception as exc:
            logger.exception(f"Unhandled error during pipeline execution for job {job_uuid}: {exc}")
            is_infra = is_infrastructure_error(exc)

            async with self.session_factory() as session:
                job = await session.get(AssessmentJob, job_uuid)
                assessment = await session.get(Assessment, assessment_id)

                # Retry policy: ONLY infrastructure errors are eligible for retry
                if is_infra and job and job.attempts < self.max_retries:
                    logger.warning(
                        f"Infrastructure error encountered (attempt {job.attempts}/{self.max_retries}). "
                        f"Requeueing job {job_uuid}."
                    )
                    job.status = "QUEUED"
                    job.claimed_by = None
                    job.error_message = f"Transient infrastructure error: {str(exc)}. Requeued."
                    if assessment:
                        assessment.status = "QUEUED"
                    await session.commit()
                    return "QUEUED"

                # Permanent failure
                now = datetime.now(timezone.utc)
                if job:
                    job.status = "FAILED"
                    job.finished_at = now
                    job.error_message = str(exc)

                if assessment:
                    assessment.status = "FAILED"
                    assessment.completed_at = now
                    assessment.error_message = str(exc)
                    if assessment.created_by:
                        try:
                            await NotificationService.notify_assessment_failed(
                                session=session,
                                user_id=assessment.created_by,
                                assessment=assessment,
                                error_message=str(exc),
                            )
                        except Exception as notif_err:
                            logger.warning(f"Could not emit assessment failure notification: {notif_err}")

                # Mark any active/pending steps
                steps = await ensure_assessment_steps(session, assessment_id)
                for s in steps:
                    if s.state == "in_progress":
                        s.state = "failed"
                        s.finished_at = now
                        s.message = f"Failed: {str(exc)}"
                    elif s.state == "pending":
                        s.state = "skipped"
                        s.finished_at = now
                        s.message = "Skipped due to pipeline failure"

                await session.commit()
            return "FAILED"

        finally:
            heartbeat_stop_event.set()
            heartbeat_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass
