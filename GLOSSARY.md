# home-ops

The home Kubernetes cluster, and the Proxmox nodes and guests next to it.

## Fleet

**Proxmox node**:
A physical server of the Proxmox cluster.
_Avoid_: PVE host, hypervisor, server

**Guest**:
A VM or an LXC container that runs on a Proxmox node.
_Avoid_: instance, machine

**Managed host**:
A Proxmox node or a guest whose operating system Ansible updates and configures.
_Avoid_: target, server

**Appliance**:
A guest whose operating system updates through its own tool, such as Home Assistant OS, TrueNAS or Talos. An appliance is not a managed host.
_Avoid_: unmanaged host

**Update**:
To install the newest packages of the current operating system release on a managed host. Apt does this with `full-upgrade` or `dist-upgrade`, and apk does it with `upgrade`.
_Avoid_: upgrade, patch

**Release upgrade**:
To move a managed host to the next operating system release, for example from Debian 13 to Debian 14.
_Avoid_: update
