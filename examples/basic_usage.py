#!/usr/bin/env python3
"""Example: Using Doppler SSH Skill in Python code."""

from doppler_ssh import DopplerSSHSkill, DopplerMode


def main():
    # Example 1: File mount mode (recommended for production)
    print("=== Mount Mode Example ===")
    skill = DopplerSSHSkill(
        project="ssh-mcp-server",
        config="prod",
        mode=DopplerMode.MOUNT,
        mount_path="/run/secrets/ssh",
        mount_max_reads=1,
    )

    with skill:
        host_config = skill.load_host_config("prod")
        print(f"Host: {host_config.host}")
        print(f"Port: {host_config.port}")
        print(f"Username: {host_config.username}")
        print(
            f"Password: {'*' * len(host_config.password) if hasattr(host_config, 'password') and host_config.password else 'N/A'}"
        )

        # Always clear sensitive data after use
        skill.secure_clear(host_config)

    # Example 2: Environment variable mode
    print("\n=== Environment Mode Example ===")
    skill = DopplerSSHSkill(
        project="ssh-mcp-server",
        config="prod",
        mode=DopplerMode.ENV,
    )

    with skill:
        host_config = skill.load_host_config("prod")
        print(f"Host: {host_config.host}")
        skill.secure_clear(host_config)

    # Example 3: Using config file
    print("\n=== Config File Example ===")
    skill = DopplerSSHSkill.from_config("config.yaml")

    with skill:
        for host_name in ["prod", "staging", "dev"]:
            host_config = skill.load_host_config(host_name)
            print(f"Loaded: {host_name} -> {host_config.host}")
            skill.secure_clear(host_config)

    # Example 4: Direct secret access
    print("\n=== Direct Secret Access ===")
    skill = DopplerSSHSkill()

    with skill:
        secret = skill.get_secret("prod", "password")
        print(f"Password: {'*' * len(secret) if secret else 'N/A'}")
        if secret:
            skill.secure_clear_string(secret)


if __name__ == "__main__":
    main()
