"""Check the reviewed Molecule commands and role lookup."""

import contextlib
import io
import os
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml


class TestRunner(unittest.TestCase):
    def test_default_scenario_sets_role_and_review_defaults(self):
        runner = runpy.run_path("runtests")
        missing = {"MOLECULE_DISTRO": "", "INFLUXDB_USER_USERNAME": ""}

        def execute(command, env):
            role = Path(env["ANSIBLE_ROLES_PATH"].split(os.pathsep)[0])
            linked_role = (role / "openwisp.influxdb").resolve()
            self.assertEqual(linked_role, Path.cwd())
            self.assertEqual(env["MOLECULE_DISTRO"], "ubuntu2404")
            self.assertEqual(command, ["molecule", "test"])
            return 0

        with patch.dict(os.environ, missing):
            with patch.object(sys, "argv", ["runtests"]):
                with patch("subprocess.call", side_effect=execute):
                    self.assertEqual(runner["main"](), 0)

    def test_local_scenario_is_accepted(self):
        runner = runpy.run_path("runtests")
        with patch.object(sys, "argv", ["runtests", "--scenario-name=local"]):
            with patch("subprocess.call", return_value=0) as call:
                self.assertEqual(runner["main"](), 0)
        expected = ["molecule", "test", "--scenario-name=local"]
        self.assertEqual(call.call_args.args[0], expected)

    def test_unsupported_arguments_are_rejected(self):
        runner = runpy.run_path("runtests")
        for arguments in (
            ["--destroy=never"],
            ["--scenario-name=local", "--syntax-check"],
        ):
            with self.subTest(arguments=arguments):
                with patch.object(sys, "argv", ["runtests", *arguments]):
                    with patch("subprocess.call") as call:
                        with contextlib.redirect_stderr(io.StringIO()):
                            self.assertEqual(runner["main"](), 2)
                            call.assert_not_called()

    def test_syntax_check_runs_without_a_container(self):
        runner = runpy.run_path("runtests")
        with patch.object(sys, "argv", ["runtests", "--syntax-check"]):
            with patch("subprocess.call", return_value=0) as call:
                self.assertEqual(runner["main"](), 0)
        self.assertEqual(
            call.call_args.args[0],
            [
                "ansible-playbook",
                "--syntax-check",
                "-i",
                "localhost,",
                "molecule/resources/converge.yml",
            ],
        )

    def test_selected_distribution_is_preserved(self):
        runner = runpy.run_path("runtests")
        with patch.dict(os.environ, {"MOLECULE_DISTRO": "debian13"}):
            with patch.object(sys, "argv", ["runtests"]):
                with patch("subprocess.call", return_value=0) as call:
                    self.assertEqual(runner["main"](), 0)
        env = call.call_args.kwargs["env"]
        self.assertEqual(env["MOLECULE_DISTRO"], "debian13")

    def test_review_distribution_uses_the_selected_matrix_row(self):
        workflow = yaml.safe_load(Path(".github/workflows/ci.yml").read_text())
        self.assertEqual(
            workflow["jobs"]["test"]["env"]["MOLECULE_DISTRO"],
            "${{ matrix.distro }}",
        )

    def test_review_uses_selected_matrix_authentication(self):
        runner = runpy.run_path("runtests")
        workflow = yaml.safe_load(Path(".github/workflows/ci.yml").read_text())
        rows = workflow["jobs"]["test"]["strategy"]["matrix"]["include"]
        selected = next(row for row in rows if row["distro"] == "debian12")
        environment = {"MOLECULE_DISTRO": "debian12"}
        with patch.dict(os.environ, environment, clear=True):
            with patch.object(sys, "argv", ["runtests"]):
                with patch("subprocess.call", return_value=0) as call:
                    self.assertEqual(runner["main"](), 0)
        env = call.call_args.kwargs["env"]
        username = selected["influxdb_user_username"]
        password = selected["influxdb_user_password"]
        self.assertTrue(env.get("INFLUXDB_USER_USERNAME") == username)
        self.assertTrue(env.get("INFLUXDB_USER_PASSWORD") == password)

    def test_explicit_authentication_is_preserved(self):
        runner = runpy.run_path("runtests")
        selected = {
            "MOLECULE_DISTRO": "debian12",
            "INFLUXDB_USER_USERNAME": "",
            "INFLUXDB_USER_PASSWORD": "",
        }
        with patch.dict(os.environ, selected, clear=True):
            with patch.object(sys, "argv", ["runtests"]):
                with patch("subprocess.call", return_value=0) as call:
                    self.assertEqual(runner["main"](), 0)
        env = call.call_args.kwargs["env"]
        self.assertEqual(env["INFLUXDB_USER_USERNAME"], "")
        self.assertEqual(env["INFLUXDB_USER_PASSWORD"], "")

    def test_role_collections_are_declared(self):
        requirements = yaml.safe_load(
            Path("molecule/resources/requirements.yml").read_text()
        )
        collections = requirements["collections"]
        names = {collection["name"] for collection in collections}
        self.assertIn("ansible.posix", names)

    def test_full_entrypoint_also_runs_runner_regressions(self):
        with patch.object(sys, "argv", ["runtests"]):
            with patch("subprocess.run") as run:
                run.return_value.returncode = 0
                with patch("subprocess.call", return_value=0):
                    with self.assertRaises(SystemExit) as result:
                        runpy.run_path("runtests", run_name="__main__")
        self.assertEqual(result.exception.code, 0)
        run.assert_called_once_with(
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-p",
                "test_runner.py",
            ]
        )

    def test_runner_regressions_can_run_without_molecule(self):
        with patch.object(sys, "argv", ["runtests", "--runner-tests"]):
            with patch("subprocess.run") as run:
                run.return_value.returncode = 0
                with patch("subprocess.call") as call:
                    with self.assertRaises(SystemExit) as result:
                        runpy.run_path("runtests", run_name="__main__")
        self.assertEqual(result.exception.code, 0)
        run.assert_called_once()
        call.assert_not_called()

    def test_failing_runner_regressions_stop_the_full_run(self):
        with patch.object(sys, "argv", ["runtests"]):
            with patch("subprocess.run") as run:
                run.return_value.returncode = 1
                with patch("subprocess.call") as call:
                    with self.assertRaises(SystemExit) as result:
                        runpy.run_path("runtests", run_name="__main__")
        self.assertEqual(result.exception.code, 1)
        call.assert_not_called()
