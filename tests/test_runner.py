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
