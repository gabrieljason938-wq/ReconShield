# ReconShield Worker Isolation & Defense-in-Depth Specification

This document details the architectural boundaries, container sandboxing, network isolation, and anti-abuse safeguards enforced on the background assessment worker (`reconshield-worker`).

---

## 1. Container Hardening Controls

The worker container executes all assessment stages in an unprivileged, restricted sandbox:

| Security Vector | Setting | Purpose |
|---|---|---|
| **User Identity** | `user: "1000:1000"` (`appuser`) | Runs as an unprivileged non-root user. Prevents privilege escalation and prevents host namespace mapping. |
| **Filesystem Security** | `read_only: true` | Container root filesystem is mounted strictly read-only. Malicious binaries or modified libraries cannot be persisted. |
| **Temporary Storage** | `tmpfs: [/tmp:rw,noexec,nosuid,size=64m, /app/logs:rw,noexec,nosuid,size=64m]` | Ephemeral in-memory filesystems with execution disabled (`noexec`) and setuid disabled (`nosuid`). |
| **Linux Capabilities** | `cap_drop: [ALL]` | All Linux kernel capabilities dropped. Worker cannot alter network routes, load kernel modules, raw sockets, or inspect other processes. |
| **Resource Constraints** | `cpus: '1.0'`, `memory: 512M` | Hard constraints on CPU and memory prevent noisy neighbor starvation, fork bombs, and memory exhaustion attacks. |

---

## 2. Network Reachability & Egress Boundaries

The worker operates across two segregated networks:
1. `reconshield-net`: Dedicated internal network connecting exclusively to `postgres` database for persistent job claiming, step tracking, and finding ingestion.
2. `reconshield-worker-egress`: Outbound egress network strictly audited by the application gateway (`backend/app/engine/net.py`).

### Permitted Reachability:
- **Internal Database:** PostgreSQL port 5432 on `reconshield-net` (TCP connect only).
- **Public Domain Name Resolution:** Standard public DNS servers (UDP/TCP 53) via custom `dns_resolver`.
- **Verified Target Perimeters:** Target hosts validated by Stage 1 Scope & Ownership verification, exclusively on permitted ports (80, 443, 8080, 8443 in `BASIC` profile; configured ~30 port list in `EXTENDED_LAB` profile).

### Prohibited Reachability (Blocked at Network & Client Layers):
- **Loopback Addresses:** `127.0.0.0/8`, `::1` (Strictly rejected with `SSRFBlockedError`).
- **Private RFC 1918 Ranges:** `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` (Blocked, unless host matches administrative `ALLOWED_LAB_SCOPES`).
- **Cloud Metadata Endpoints:** `169.254.169.254`, `fd00:ec2::254`, `metadata.google.internal` (Unconditionally blocked with immediate abort).
- **Carrier-Grade NAT & Link-Local:** `100.64.0.0/10`, `169.254.0.0/16`.
- **Multicast, Broadcast & Reserved:** `224.0.0.0/4`, `240.0.0.0/4`, `255.255.255.255`.
- **Docker Host Internal Bridge:** `172.17.0.1`, `host.docker.internal`.

---

## 3. Hostile Target Protection

The worker's network client (`AuditedNetworkClient`) enforces runtime defensive controls against intentionally disruptive or malicious targets:

1. **Decompression Bomb Guard:**
   - Inbound HTTP responses with compression (`gzip`, `deflate`, `br`) are streamed in memory with a hard cap at `ENGINE_MAX_DECOMPRESSED_SIZE_BYTES` (10 MB).
   - If uncompressed byte volume exceeds 10 MB, the connection is instantly aborted with `OversizedResponseError`.
2. **Slow Response / Tarpit Mitigation:**
   - Enforces strict socket connection timeout (`ENGINE_CONNECT_TIMEOUT_SECONDS = 5.0s`) and read timeout (`ENGINE_READ_TIMEOUT_SECONDS = 10.0s`).
   - Endless streams or slowloris-style drip feeds are terminated upon reaching total byte caps or timeout expiration.
3. **Sensitive Evidence Redaction:**
   - All session cookies, bearer tokens, authorization credentials, and URL authentication parameters (`user:pass@host`) are stripped before writing to `request_logs` or `findings` tables.
4. **Emergency Kill-Switch (`ENGINE_KILL_SWITCH`):**
   - Immediate administrative abort through `POST /api/v1/admin/kill-switch`.
   - Halts all active TCP connections, marks in-flight jobs `CANCELLED`, and rejects any new job claims.
