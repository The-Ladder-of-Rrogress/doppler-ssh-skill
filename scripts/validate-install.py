#!/usr/bin/env python3
"""
Validate installation of doppler-ssh-skill.

This script checks if all required dependencies and configurations are properly installed.

Usage:
    validate-install.py [-v] [--fix]
"""

import argparse
import os
import shutil
import subprocess
import sys
import logging
from pathlib import Path
from typing import List, Tuple, Optional


logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


class InstallValidator:
    def __init__(self, verbose: bool = False, fix: bool = False):
        self.verbose = verbose
        self.fix = fix
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.passed = 0

        if verbose:
            logger.setLevel(logging.DEBUG)

    def check(self, name: str, condition: bool, error_msg: str = "", fix_msg: str = "") -> bool:
        if condition:
            logger.info(f"✓ {name}")
            self.passed += 1
            return True
        else:
            if error_msg:
                logger.error(f"✗ {name}: {error_msg}")
                self.errors.append(f"{name}: {error_msg}")
            elif fix_msg:
                logger.warning(f"✗ {name}: {fix_msg}")
                self.warnings.append(f"{name}: {fix_msg}")
            else:
                logger.warning(f"✗ {name}")
                self.warnings.append(name)
            return False

    def check_command(self, name: str, command: str) -> bool:
        result = shutil.which(command)
        return self.check(
            name,
            result is not None,
            f"Command '{command}' not found",
            f"Command '{command}' not in PATH",
        )

    def check_python_module(self, name: str, module: str) -> bool:
        try:
            __import__(module)
            return self.check(name, True)
        except ImportError:
            return self.check(
                name, False, f"Python module '{module}' not installed", f"Run: pip install {module}"
            )

    def check_file(self, name: str, path: str, required: bool = True) -> bool:
        exists = Path(path).expanduser().exists()
        return self.check(
            name,
            exists,
            f"Required file not found: {path}",
            None if required else f"Optional file not found: {path}",
        )

    def check_env(self, name: str, var: str, required: bool = True) -> bool:
        exists = var in os.environ
        return self.check(
            name,
            exists,
            f"Required environment variable not set: {var}",
            None if required else f"Environment variable not set: {var}",
        )

    def run_command(self, cmd: List[str]) -> Tuple[int, str, str]:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "Command timed out"
        except FileNotFoundError:
            return -1, "", "Command not found"
        except Exception as e:
            return -1, "", str(e)

    def validate_python(self) -> bool:
        logger.info("Validating Python environment...")

        self.check_command("Python 3", "python3") or self.check_command("Python 3", "python")

        self.check_python_module("requests", "requests")
        self.check_python_module("pyyaml", "yaml")
        self.check_python_module("cryptography", "cryptography")
        self.check_python_module("keyring", "keyring")

        return len(self.errors) == 0

    def validate_doppler(self) -> bool:
        logger.info("Validating Doppler CLI...")

        self.check_command("Doppler CLI", "doppler")

        code, stdout, _ = self.run_command(["doppler", "--version"])
        self.check(
            "Doppler CLI version",
            code == 0,
            f"Failed to get Doppler version: {stdout}",
            "Doppler CLI not configured",
        )

        return len(self.errors) == 0

    def validate_ssh(self) -> bool:
        logger.info("Validating SSH configuration...")

        ssh_dir = Path("~/.ssh").expanduser()
        self.check("SSH directory exists", ssh_dir.exists(), f"SSH directory not found: {ssh_dir}")

        if ssh_dir.exists():
            key_files = ["id_rsa", "id_ed25519"]
            for key in key_files:
                key_path = ssh_dir / key
                if key_path.exists():
                    self.check(f"SSH key {key} exists", key_path.exists())
                    break
            else:
                self.warnings.append("No SSH key found")

        return len(self.errors) == 0

    def validate_config(self) -> bool:
        logger.info("Validating configuration...")

        config_paths = [
            "~/.doppler-ssh/config/settings.yaml",
            "~/.config/doppler-ssh/settings.yaml",
            "./config.yaml",
            "./settings.yaml",
        ]

        config_found = False
        for path in config_paths:
            if Path(path).expanduser().exists():
                config_found = True
                self.check(f"Config file found: {path}", True)
                break

        if not config_found:
            self.warnings.append("No config file found")

        return len(self.errors) == 0

    def validate_installation(self) -> bool:
        logger.info("Validating doppler-ssh-skill installation...")

        try:
            from doppler_ssh import main

            self.check("doppler_ssh module", True)
        except ImportError as e:
            self.check("doppler_ssh module", False, str(e), "Install with: pip install -e .")

        return len(self.errors) == 0

    def run(self) -> int:
        logger.info("=" * 50)
        logger.info("Starting installation validation...")
        logger.info("=" * 50)

        all_valid = True

        all_valid &= self.validate_python()
        all_valid &= self.validate_doppler()
        all_valid &= self.validate_ssh()
        all_valid &= self.validate_config()
        all_valid &= self.validate_installation()

        logger.info("=" * 50)
        logger.info(f"Validation complete: {self.passed} checks passed")
        logger.info("=" * 50)

        if self.errors:
            logger.error(f"ERRORS ({len(self.errors)}):")
            for error in self.errors:
                logger.error(f"  - {error}")

        if self.warnings:
            logger.warning(f"WARNINGS ({len(self.warnings)}):")
            for warning in self.warnings:
                logger.warning(f"  - {warning}")

        if all_valid:
            logger.info("✓ All validations passed!")
            return 0
        else:
            logger.error("✗ Validation failed")
            return 1


def main():
    parser = argparse.ArgumentParser(
        description="Validate installation of doppler-ssh-skill.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    validate-install.py
    validate-install.py -v
    validate-install.py --fix
        """,
    )

    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")

    parser.add_argument("--fix", action="store_true", help="Attempt to fix issues automatically")

    args = parser.parse_args()

    validator = InstallValidator(verbose=args.verbose, fix=args.fix)

    return validator.run()


if __name__ == "__main__":
    sys.exit(main())
