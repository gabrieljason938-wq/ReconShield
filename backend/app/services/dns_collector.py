import logging
from typing import Any, Callable, Dict, List, Optional
import dns.exception
import dns.flags
import dns.resolver

logger = logging.getLogger("reconshield.engine.dns")

RecordResolverType = Callable[[str, str], List[str]]


def default_dns_query(qname: str, rdtype: str) -> List[str]:
    """Queries DNS records using dnspython resolver."""
    try:
        resolver = dns.resolver.Resolver()
        resolver.timeout = 3.0
        resolver.lifetime = 3.0
        answers = resolver.resolve(qname, rdtype)
        results: List[str] = []
        for rdata in answers:
            results.append(rdata.to_text().strip('"'))
        return results
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.NoNameservers, dns.exception.Timeout):
        return []
    except Exception as exc:
        logger.debug(f"DNS query error for {qname} ({rdtype}): {exc}")
        return []


def default_dnssec_check(hostname: str) -> bool:
    """Checks for DNSSEC presence on hostname via DNSKEY or RRSIG records."""
    try:
        resolver = dns.resolver.Resolver()
        resolver.timeout = 3.0
        resolver.lifetime = 3.0
        # Try DNSKEY
        try:
            answers = resolver.resolve(hostname, "DNSKEY")
            if len(answers) > 0:
                return True
        except Exception as exc:
            logger.debug(f"DNSKEY check: {exc}")

        # Try RRSIG
        try:
            answers = resolver.resolve(hostname, "RRSIG")
            if len(answers) > 0:
                return True
        except Exception as exc:
            logger.debug(f"RRSIG check: {exc}")

        return False
    except Exception:
        return False


def collect_dns_records(
    hostname: str,
    query_func: Optional[RecordResolverType] = None,
    dnssec_func: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    """
    Collects canonical DNS intelligence for Stage 2:
    - A, AAAA, CNAME, NS, MX, TXT, CAA records
    - SPF presence (TXT record on hostname starting with 'v=spf1')
    - DMARC presence (TXT record on '_dmarc.<hostname>' starting with 'v=DMARC1')
    - DNSSEC presence (DNSKEY / RRSIG)
    """
    query = query_func or default_dns_query
    dnssec_checker = dnssec_func or default_dnssec_check
    clean_host = hostname.strip().rstrip(".")

    a_records = query(clean_host, "A")
    aaaa_records = query(clean_host, "AAAA")
    cname_records = query(clean_host, "CNAME")
    ns_records = query(clean_host, "NS")
    mx_records = query(clean_host, "MX")
    txt_records = query(clean_host, "TXT")
    caa_records = query(clean_host, "CAA")

    # SPF detection: TXT record on host starting with v=spf1
    spf_record = next((t for t in txt_records if t.lower().startswith("v=spf1")), None)
    has_spf = spf_record is not None

    # DMARC detection: TXT record on _dmarc.<hostname>
    dmarc_qname = f"_dmarc.{clean_host}"
    dmarc_txts = query(dmarc_qname, "TXT")
    dmarc_record = next((t for t in dmarc_txts if t.lower().startswith("v=dmarc1")), None)
    has_dmarc = dmarc_record is not None

    # DNSSEC detection
    has_dnssec = dnssec_checker(clean_host)

    return {
        "hostname": clean_host,
        "a": a_records,
        "aaaa": aaaa_records,
        "cname": cname_records,
        "ns": ns_records,
        "mx": mx_records,
        "txt": txt_records,
        "caa": caa_records,
        "has_spf": has_spf,
        "spf_record": spf_record,
        "has_dmarc": has_dmarc,
        "dmarc_record": dmarc_record,
        "has_dnssec": has_dnssec,
    }


def extract_apex_domain(hostname: str) -> str:
    """Extracts base apex domain from hostname (e.g. demo.example.com -> example.com)."""
    parts = hostname.strip().rstrip(".").split(".")
    if len(parts) <= 2:
        return hostname
    return ".".join(parts[-2:])
