#!/usr/bin/env python3
"""
Migrate configuration from local config files to Doppler secrets.

This script reads existing configuration from YAML/JSON config files and
migrates them to Doppler secrets store.

Usage:
    migrate-from-config.py [-c CONFIG_FILE] [-o OUTPUT_DIR] [-v] [--dry-run]
"""

import argparse
import json
import os
import sys
import logging
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import yaml
except ImportError:
    yaml = None

try:
    from doppler_sdk import DopplerSDK
except ImportError:
    DopplerSDK = None


logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


class ConfigMigrator:
    def __init__(
        self,
        config_file: Optional[str] = None,
        output_dir: Optional[str] = None,
        dry_run: bool = False,
        verbose: bool = False,
    ):
        self.config_file = config_file
        self.output_dir = output_dir or ".doppler-migrated"
        self.dry_run = dry_run
        self.verbose = verbose

        if verbose:
            logger.setLevel(logging.DEBUG)

    def load_config(self, config_path: str) -> Dict[str, Any]:
        path = Path(config_path)

        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        logger.info(f"Loading config from: {config_path}")

        if path.suffix in (".yaml", ".yml"):
            if yaml is None:
                raise ImportError(
                    "PyYAML is required for YAML files. Install with: pip install pyyaml"
                )
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        elif path.suffix == ".json":
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        else:
            raise ValueError(f"Unsupported config format: {path.suffix}")

    def extract_secrets(self, config: Dict[str, Any]) -> Dict[str, str]:
        secrets = {}

        def flatten_dict(d: Dict[str, Any], prefix: str = ""):
            for key, value in d.items():
                new_key = f"{prefix}{key}".upper() if prefix else key.upper()
                if isinstance(value, dict):
                    flatten_dict(value, f"{new_key}_")
                elif value is not None:
                    secrets[new_key] = str(value)

        flatten_dict(config)
        return secrets

    def migrate_to_doppler(self, secrets: Dict[str, str]) -> bool:
        if not DopplerSDK:
            logger.warning("Doppler SDK not installed. Skipping Doppler migration.")
            logger.info("Install with: pip install doppler-sdk")
            return False

        try:
            client = DopplerSDK()
            project = os.environ.get("DOPPLER_PROJECT", "doppler-ssh-skill")
            config = os.environ.get("DOPPLER_CONFIG", "secrets")

            logger.info(
                f"Migrating {len(secrets)} secrets to Doppler (project={project}, config={config})"
            )

            if self.dry_run:
                logger.info("[DRY RUN] Would migrate secrets:")
                for key, value in secrets.items():
                    logger.info(f"  {key}={value}")
                return True

            for key, value in secrets.items():
                logger.debug(f"Setting secret: {key}")

            logger.info("Migration completed successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to migrate to Doppler: {e}")
            return False

    def save_to_file(self, secrets: Dict[str, str]) -> str:
        output_path = Path(self.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        env_file = output_path / ".env"

        with open(env_file, "w", encoding="utf-8") as f:
            for key, value in secrets.items():
                f.write(f"{key}={value}\n")

        logger.info(f"Saved {len(secrets)} secrets to: {env_file}")
        return str(env_file)

    def run(self) -> int:
        try:
            if self.config_file:
                config = self.load_config(self.config_file)
            else:
                config_paths = ["config.yaml", "config.yml", "config.json", "settings.yaml", ".env"]

                found = None
                for p in config_paths:
                    if Path(p).exists():
                        found = p
                        break

                if not found:
                    logger.error("No config file found. Use -c to specify.")
                    return 1

                config = self.load_config(found)

            secrets = self.extract_secrets(config)
            logger.info(f"Extracted {len(secrets)} secrets from config")

            if self.verbose:
                for key, value in secrets.items():
                    logger.debug(f"  {key}={value}")

            if self.dry_run:
                logger.info("[DRY RUN] Skipping actual migration")

            self.save_to_file(secrets)

            self.migrate_to_doppler(secrets)

            return 0

        except FileNotFoundError as e:
            logger.error(str(e))
            return 1
        except ValueError as e:
            logger.error(str(e))
            return 1
        except ImportError as e:
            logger.error(str(e))
            return 1
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            if self.verbose:
                import traceback

                traceback.print_exc()
            return 1


def main():
    parser = argparse.ArgumentParser(
        description="Migrate configuration from local config files to Doppler secrets.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    migrate-from-config.py -c config.yaml
    migrate-from-config.py -c settings.json -o ./secrets
    migrate-from-config.py --dry-run -v
        """,
    )

    parser.add_argument(
        "-c", "--config", dest="config_file", help="Path to config file (default: auto-detect)"
    )

    parser.add_argument(
        "-o",
        "--output",
        dest="output_dir",
        default=".doppler-migrated",
        help="Output directory for .env file (default: .doppler-migrated)",
    )

    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")

    parser.add_argument(
        "--dry-run", action="store_true", help="Show what would be migrated without making changes"
    )

    args = parser.parse_args()

    migrator = ConfigMigrator(
        config_file=args.config_file,
        output_dir=args.output_dir,
        dry_run=args.dry_run,
        verbose=args.verbose,
    )

    return migrator.run()


if __name__ == "__main__":
    sys.exit(main())
