# AGENTS.md

## Project Overview

This repository maintains the OpenWISP InfluxDB Ansible role. Role tasks live
in `tasks/`, and Molecule scenarios live in `molecule/`.

## Source of Truth

- Use `README.md` for role behavior and development instructions.
- Use `.github/workflows/ci.yml` for supported distributions and CI commands.
- Use GitHub issue and pull request templates for GitHub content when present.

## Development and Testing

- Preserve role variables and deployment behavior.
- Use `./install-ci-deps.sh` for CI and review dependencies.
- Run `./runtests --syntax-check` for a focused check and `./runtests` for the
  default Molecule scenario. Use `./runtests --scenario-name=local` for the
  multi-distribution local scenario.
- Run focused checks and `./run-qa-checks` locally for CI and test-entry-point
  changes. Require the relevant full Molecule scenarios in CI.
