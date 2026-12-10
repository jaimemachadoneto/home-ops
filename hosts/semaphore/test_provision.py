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

    def test_host_key_checking_is_not_disabled(self):
        value = provision.ENVIRONMENT_VARS.get("ANSIBLE_HOST_KEY_CHECKING", "True")
        self.assertNotEqual(value.lower(), "false")


if __name__ == "__main__":
    unittest.main()
