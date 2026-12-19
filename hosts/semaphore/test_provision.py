import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

sys.path.insert(0, str(HERE))
os.environ.pop("SEMAPHORE_TOKEN", None)
import provision  # noqa: E402  (importing makes no network call)


class ProvisionConfigTest(unittest.TestCase):
    def test_each_template_playbook_exists(self):
        for tpl in provision.TEMPLATES:
            with self.subTest(template=tpl["name"]):
                self.assertTrue((REPO / tpl["playbook"]).is_file(), tpl["playbook"])

    def test_each_schedule_names_a_template(self):
        names = {tpl["name"] for tpl in provision.TEMPLATES}
        for sched in provision.SCHEDULES:
            with self.subTest(schedule=sched["template"]):
                self.assertIn(sched["template"], names)

    def _payload(self, name):
        spec = next(t for t in provision.TEMPLATES if t["name"] == name)
        return provision.template_payload(spec, 1, 2, 3, 4)

    def test_update_template_arguments_are_a_json_string(self):
        self.assertEqual(
            self._payload("update")["arguments"], '["--limit", "all:!semaphore"]'
        )

    def test_update_proxmox_template_has_no_arguments(self):
        self.assertEqual(self._payload("update-proxmox")["arguments"], "[]")

    def test_update_proxmox_has_no_schedule(self):
        self.assertNotIn(
            "update-proxmox", {s["template"] for s in provision.SCHEDULES}
        )

    # Without this schedule the weekly update stops and no other test fails.
    def test_update_runs_on_sunday_at_0500(self):
        self.assertIn(
            {"template": "update", "cron": "0 5 * * 0"}, provision.SCHEDULES
        )

    def test_host_key_checking_is_not_disabled(self):
        value = provision.ENVIRONMENT_VARS.get("ANSIBLE_HOST_KEY_CHECKING", "True")
        self.assertNotEqual(value.lower(), "false")


if __name__ == "__main__":
    unittest.main()
