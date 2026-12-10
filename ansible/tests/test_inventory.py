"""Examine the inventory as Ansible reads it (ansible-inventory --list)."""
import json
import os
import subprocess
import sys
import unittest

ANSIBLE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
APPLIANCES = {"ha", "nas"}


def load():
    out = subprocess.run(
        # Run from another directory: group_vars must load from the inventory path.
        ["ansible-inventory", "-i", os.path.join(ANSIBLE_DIR, "inventory", "hosts.yml"), "--list"],
        cwd=os.path.join(ANSIBLE_DIR, ".."),
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out)


class InventoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = load()
        cls.hosts = cls.inv["_meta"]["hostvars"]

    def members(self, group):
        g = self.inv.get(group, {})
        found = set(g.get("hosts", []))
        for child in g.get("children", []):
            found |= self.members(child)
        return found

    def test_each_host_has_an_ip_in_ansible_host(self):
        for name, v in self.hosts.items():
            ip = v.get("ansible_host", "")
            self.assertRegex(ip, r"^\d+\.\d+\.\d+\.\d+$", name)

    def test_no_dot_in_host_name(self):
        for name in self.hosts:
            self.assertNotIn(".", name)

    def test_apt_and_alpine_hosts_are_in_lxc_or_proxmox(self):
        placed = self.members("lxc") | self.members("proxmox")
        for group in ("apt", "alpine"):
            for name in self.members(group):
                self.assertIn(name, placed, f"{name} of {group}")

    def test_proxmox_nodes_are_apt_hosts(self):
        self.assertLessEqual(self.members("proxmox"), self.members("apt"))

    def test_every_host_has_a_package_manager_group(self):
        self.assertEqual(
            self.members("apt") | self.members("alpine"), set(self.hosts)
        )

    def test_each_ip_has_one_known_hosts_line(self):
        with open(os.path.join(ANSIBLE_DIR, "known_hosts")) as f:
            ips = [line.split()[0] for line in f if line.strip()]
        for name, v in self.hosts.items():
            self.assertEqual(ips.count(v["ansible_host"]), 1, name)

    def test_known_hosts_path_does_not_depend_on_cwd(self):
        inventory_dir = os.path.join(ANSIBLE_DIR, "inventory")
        for name, v in self.hosts.items():
            args = v.get("ansible_ssh_common_args", "")
            self.assertIn("UserKnownHostsFile=", args, name)
            self.assertIn("{{ inventory_dir }}", args, name)
            args = args.replace("{{ inventory_dir }}", inventory_dir)
            path = os.path.normpath(args.split("UserKnownHostsFile=", 1)[1].split()[0])
            self.assertTrue(os.path.isfile(path), f"{name}: {path}")

    # The update template of Semaphore excludes a host by name. A rename in one
    # place only would let Semaphore update itself during its own job.
    def test_host_that_the_update_limit_excludes_exists(self):
        sys.path.insert(0, os.path.join(ANSIBLE_DIR, "..", "hosts", "semaphore"))
        import provision  # importing makes no network call

        args = next(t["arguments"] for t in provision.TEMPLATES if t["name"] == "update")
        limit = args[args.index("--limit") + 1]
        excluded = [p[1:] for p in limit.split(":") if p.startswith("!")]
        self.assertEqual(excluded, ["semaphore"])
        for name in excluded:
            self.assertIn(name, self.members("lxc"))

    def test_group_vars_are_loaded(self):
        for name, v in self.hosts.items():
            self.assertEqual(v.get("ansible_python_interpreter"), "/usr/bin/python3", name)
        for name in self.members("zigbee2mqtt"):
            for var in ("z2m_watchdog_interval", "z2m_watchdog_fail_threshold",
                        "z2m_watchdog_max_restarts", "z2m_watchdog_allow_reboot",
                        "z2m_watchdog_reboot_cooldown"):
                self.assertIn(var, self.hosts[name], name)

    def test_no_appliance(self):
        for name in self.hosts:
            self.assertNotIn(name, APPLIANCES)
            self.assertFalse(name.startswith(("talos", "ha-", "nas-")), name)

    def test_fourteen_managed_hosts(self):
        self.assertEqual(len(self.hosts), 14)

    def test_groups(self):
        self.assertEqual(len(self.members("proxmox")), 3)
        self.assertEqual(len(self.members("lxc")), 11)
        self.assertEqual(len(self.members("alpine")), 2)
        self.assertEqual(self.members("zigbee2mqtt"), self.members("alpine"))
        self.assertNotIn("semaphore", self.inv)


if __name__ == "__main__":
    unittest.main()
