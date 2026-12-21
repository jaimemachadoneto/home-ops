# ${SECRET_DOMAIN} — Homelab Context for Claude Code

> **Status: target-state design — not yet implemented.** This document captures the *planned* future network and stack (see [`network.md`](./network.md) for the full design). It is **not** an accurate description of the cluster running in this repo today. The current setup is Talos-based, runs on a flat `10.30.0.0/16` network (kube-api VIP `10.30.6.50`, Cilium LB pool `10.30.6.30-199`), uses ingress-nginx for ingress, and has IoT devices on VLAN 303 (`10.1.3.0/24` via multus). When working on this repo *today*, defer to the actual manifests under `kubernetes/` rather than the target state described below.

This document gives Claude Code full context about the homelab network, infrastructure stack, and conventions so it can generate accurate configuration files without needing repeated explanation.

---

## Owner

Jaime Machado Leite — Barcelona, Spain.

---

## Network Overview

6 VLANs on a UniFi UCG-Fiber gateway. ISP is Digi Spain via PPPoE, ONT in bridge mode.

| VLAN | Name | Subnet | Gateway | Purpose |
|---|---|---|---|---|
| 10 | Main | 10.30.10.0/23 | 10.30.10.1 | Laptops, phones, desktops |
| 20 | IoT | 10.30.20.0/23 | 10.30.20.1 | Smart home devices, cameras, printers |
| 30 | Media | 10.30.30.0/23 | 10.30.30.1 | TVs, Alexas, streaming sticks |
| 40 | Guest | 10.30.40.0/23 | 10.30.40.1 | Isolated internet-only |
| 50 | Services | 10.30.50.0/23 | 10.30.50.1 | K8s nodes, NAS, HA, Plex |
| untagged | Management | 10.30.3.0/24 | 10.30.3.1 | UCG, switches, APs, Proxmox nodes |
| 70 | AI Agents | 10.30.70.0/24 | 10.30.70.1 | Holds AI agents. No firewall rules are documented yet. |

### Key Static IPs

| IP | Role |
|---|---|
| 10.30.3.1 | UCG-Fiber |
| 10.30.3.2 | Proxmox node `tiny` (gateway 10.30.3.1) |
| 10.30.3.3 | Proxmox node `ares` (gateway 10.30.3.1) |
| 10.30.3.5 | Proxmox node `jmn-medusa` (gateway 10.30.3.1) |
| 10.30.20.5 | Home Assistant (IoT NIC) |
| 10.30.50.5 | Home Assistant (Services NIC — primary) |
| 10.30.50.6 | Plex VM |
| 10.30.50.10–20 | Kubernetes control plane nodes |
| 10.30.50.21–49 | Kubernetes worker nodes |
| 10.30.50.200 | Cilium Gateway LoadBalancer IP — single entry point for all services |
| 10.30.50.201–220 | Cilium LB IPAM pool |

---

## Infrastructure Stack

### Hypervisor

- **Proxmox VE** — 3-node cluster
- Nodes on the **Management network** (untagged, `10.30.3.0/24`, gateway `10.30.3.1`): `10.30.3.2`, `10.30.3.3`, `10.30.3.5`
- The switch port of each Proxmox node is a trunk. It carries the untagged Management network and VLANs 50 and 20.
- All three nodes use the gateway `10.30.3.1` (UCG).
- Bridge: `vmbr0`, VLAN-aware, `bridge-vids 2-4094`

### Kubernetes

- home-ops-00 to home-ops-02 run as VMs on Proxmox
- home-ops-03 (8 GB) and home-ops-04 (16 GB) run Talos on bare metal. Both
  are Intel N100 GPU workers. Their switch ports are access ports on VLAN 50,
  and `net.ifnames=0` keeps the NIC name `eth0`
- Frigate prefers home-ops-04. home-ops-03 is its failover node
- All nodes on **VLAN 50 (Services)** only — single NIC
- CNI: **Cilium** with Gateway API, LB IPAM, and L2 announcements enabled
- Service mesh: **Istio**
- Ingress: **Cilium Gateway API** (not Nginx Ingress)
  - `GatewayClass` name: `cilium`
  - Controller: `io.cilium/gateway-controller`
- Gateway IP: `10.30.50.200` (pinned via `cilium.io/lb-ipam-ips` annotation)
- Gateway namespace: `networking`
- Gateway name: `main-gateway`
- All services exposed via `HTTPRoute` referencing `main-gateway`

### TLS / Certificates

- **cert-manager** manages all certificates
- **ClusterIssuer**: `letsencrypt-prod` (and `letsencrypt-staging` for testing)
- Challenge: **DNS-01 via Cloudflare**
- Cloudflare API token secret: `cloudflare-api-token` in namespace `cert-manager`
- One wildcard certificate:
  - Resource: `home-ops-jmn-dev` in namespace `networking`
  - Secret: `home-ops-jmn-tls` in namespace `networking`
  - Covers: `*.${SECRET_DOMAIN}` and `${SECRET_DOMAIN}`
- Gateway references this secret — no per-service certificates

### DNS

- **UniFi UCG-Fiber built-in DNS** — no Pi-hole
- Each VLAN uses its UCG gateway IP as DNS resolver
- Custom records in **UniFi → Settings → DNS → Local DNS Records**
- Every `*.${SECRET_DOMAIN}` subdomain → `10.30.50.200`
- No wildcard DNS support — each subdomain added individually
- Upstream: `1.1.1.1` / `9.9.9.9`

### Home Assistant

- Docker container (`ghcr.io/home-assistant/home-assistant:stable`)
- Linux VM on Proxmox, `--network host`
- Single VM NIC trunking VLANs 50 and 20 via subinterfaces:
  - `eth0.50` → `10.30.50.5/23`, gateway `10.30.50.1` (default route)
  - `eth0.20` → `10.30.20.5/23`, no gateway (on-link only)
- HA reaches IoT devices directly via `eth0.20` — no firewall rules needed
- Exposed via Gateway at `home.${SECRET_DOMAIN}`
- No NIC on Management, Main (10), or Media (30)

### Plex

- VM on Proxmox in Services VLAN: `10.30.50.6`, port `32400`
- Exposed via Gateway at `plex.${SECRET_DOMAIN}`
- Media VLAN devices connect via `https://plex.${SECRET_DOMAIN}` (manual server entry in Plex client)

---

## Conventions

### Kubernetes Namespaces

| Namespace | Purpose |
|---|---|
| `networking` | Gateway, GatewayClass, wildcard cert |
| `cert-manager` | cert-manager installation |
| `external-services` | Service + Endpoints + HTTPRoute for non-cluster hosts |
| `monitoring` | Prometheus, Grafana, Alertmanager, Uptime Kuma |
| `longhorn-system` | Longhorn storage |
| `argocd` | ArgoCD |

### Adding a New In-Cluster Service

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: <service-name>
  namespace: <namespace>
spec:
  parentRefs:
    - name: main-gateway
      namespace: networking
      sectionName: https
  hostnames:
    - <service-name>.${SECRET_DOMAIN}
  rules:
    - backendRefs:
        - name: <k8s-service-name>
          port: <port>
```

Then add UniFi DNS record: `<service-name>.${SECRET_DOMAIN} → 10.30.50.200`

### Adding a Non-Cluster Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: <name>
  namespace: external-services
spec:
  clusterIP: None
  ports:
    - name: http
      port: <port>
---
apiVersion: v1
kind: Endpoints
metadata:
  name: <name>
  namespace: external-services
subsets:
  - addresses:
      - ip: <static-ip>
    ports:
      - name: http
        port: <port>
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: <name>
  namespace: external-services
spec:
  parentRefs:
    - name: main-gateway
      namespace: networking
      sectionName: https
  hostnames:
    - <name>.${SECRET_DOMAIN}
  rules:
    - backendRefs:
        - name: <name>
          port: <port>
```

Then add UniFi DNS record: `<name>.${SECRET_DOMAIN} → 10.30.50.200`

### File Layout

```text
k8s/
├── networking/           # Gateway, GatewayClass, cert
├── cert-manager/         # Issuers, Cloudflare secret
├── cilium/               # LB pool, L2 announcement
├── external-services/    # Non-cluster service proxies
└── apps/
    ├── monitoring/
    ├── longhorn/
    └── argocd/
```

### Secrets

- Never commit secrets to Git
- Use sealed-secrets or external-secrets for anything in Git
- Cloudflare API token scoped to DNS Edit on `${SECRET_DOMAIN}` only

---

## Current Services

### External (non-cluster)

| Subdomain | Target IP | Port |
|---|---|---|
| home.${SECRET_DOMAIN} | 10.30.50.5 | 8123 |
| plex.${SECRET_DOMAIN} | 10.30.50.6 | 32400 |
| pve.${SECRET_DOMAIN} | 10.30.3.2 | 8006 |
| nas.${SECRET_DOMAIN} | 10.30.50.7 | 443 |

### In-Cluster

| Subdomain | Namespace |
|---|---|
| grafana.${SECRET_DOMAIN} | monitoring |
| prometheus.${SECRET_DOMAIN} | monitoring |
| longhorn.${SECRET_DOMAIN} | longhorn-system |
| uptime.${SECRET_DOMAIN} | monitoring |

---

## Firewall Summary

Default deny inter-VLAN. Explicit allows:

| Source | Destination | Ports | Reason |
|---|---|---|---|
| Main (10) | 10.30.50.200 | 443, 80 | All services via Gateway |
| Main (10) | Management | 8006, 22 | Proxmox/UCG admin |
| Media (30) | 10.30.50.200 | 443 | Plex + Services via Gateway |
| Management | Services (50) | 22 | VM management |
| Management | Internet | any | Updates, VPN |
| Services (50) | Internet | any | Image pulls, cert issuance |
| IoT (20) | everywhere internal | — | Blocked |
| Media (30) | Management | — | Blocked |
| Guest (40) | everywhere internal | — | Blocked |

HA → IoT is on-link via `eth0.20` — no firewall rule needed.

---

## Domain

`${SECRET_DOMAIN}` — DNS managed via **Cloudflare** (authoritative).

Internal: UCG-Fiber custom records override for `*.${SECRET_DOMAIN}` → `10.30.50.200`.
External: cert-manager uses Cloudflare API for DNS-01 challenge (`_acme-challenge.${SECRET_DOMAIN}` TXT record, created and removed automatically).

---

*Last updated: June 2026*
