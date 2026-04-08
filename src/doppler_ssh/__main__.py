"""CLI entry point for Doppler SSH Skill."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table

from doppler_ssh import DopplerSSHSkill, __version__
from doppler_ssh.core.config import DopplerConfig, DopplerMode


console = Console()


def setup_logging(verbose: bool = False) -> logging.Logger:
    """设置日志."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    return logging.getLogger(__name__)


@click.group()
@click.version_option(version=__version__, prog_name="doppler-ssh-skill")
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """Doppler SSH Skill - 企业级 SSH 密钥管理."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["logger"] = setup_logging(verbose)


@cli.command()
@click.option("--project", "-p", required=True, help="Doppler project name")
@click.option("--config", "-c", default="dev", help="Doppler config name")
@click.option("--mode", "-m", type=click.Choice(["env", "mount"]), default="mount",
              help="Mode: env (environment variables) or mount (file mount, recommended)")
@click.option("--mount-path", default="/run/secrets/ssh", help="Mount path (mount mode only)")
@click.option("--token", "-t", envvar="DOPPLER_TOKEN", help="Doppler Service Token")
@click.option("--host", "-h", required=True, help="Host name to load")
@click.pass_context
def load(
    ctx: click.Context,
    project: str,
    config: str,
    mode: str,
    mount_path: str,
    token: Optional[str],
    host: str
) -> None:
    """Load host configuration from Doppler."""
    logger = ctx.obj["logger"]
    
    try:
        skill = DopplerSSHSkill(
            project=project,
            config=config,
            mode=DopplerMode(mode),
            mount_path=mount_path,
            service_token=token,
            logger=logger
        )
        
        with skill:
            host_config = skill.load_host_config(host)
            
            # 显示结果（脱敏）
            console.print(f"[green]Loaded configuration for host: {host}[/green]")
            console.print(f"  Auth source: {host_config.auth_source}")
            console.print(f"  Auth type: {host_config.auth_type}")
            console.print(f"  Has password: {host_config.password is not None}")
            console.print(f"  Has key passphrase: {host_config.key_passphrase is not None}")
            console.print(f"  Has sudo password: {host_config.sudo_password is not None}")
            
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.option("--config", "-c", required=True, type=click.Path(exists=True),
              help="Path to config.yaml")
@click.pass_context
def validate(ctx: click.Context, config: str) -> None:
    """Validate Doppler configuration."""
    logger = ctx.obj["logger"]
    
    try:
        # 加载配置
        doppler_cfg = DopplerConfig.from_yaml(config)
        doppler_cfg.validate()
        
        # 创建 skill 验证
        skill = DopplerSSHSkill(
            project=doppler_cfg.project,
            config=doppler_cfg.config,
            mode=doppler_cfg.mode,
            mount_path=doppler_cfg.mount_path,
            service_token=doppler_cfg.service_token,
            logger=logger
        )
        
        result = skill.validate_setup()
        
        # 显示结果
        if result["valid"]:
            console.print("[green]✓ Configuration is valid[/green]")
        else:
            console.print("[red]✗ Configuration is invalid[/red]")
        
        # 显示信息
        if result["info"]:
            console.print("\n[blue]Info:[/blue]")
            for key, value in result["info"].items():
                console.print(f"  {key}: {value}")
        
        # 显示警告
        if result["warnings"]:
            console.print("\n[yellow]Warnings:[/yellow]")
            for warning in result["warnings"]:
                console.print(f"  ⚠ {warning}")
        
        # 显示错误
        if result["errors"]:
            console.print("\n[red]Errors:[/red]")
            for error in result["errors"]:
                console.print(f"  ✗ {error}")
        
        if not result["valid"]:
            sys.exit(1)
            
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.option("--project", "-p", required=True, help="Doppler project name")
@click.option("--config", "-c", default="dev", help="Doppler config name")
@click.option("--token", "-t", envvar="DOPPLER_TOKEN", help="Doppler Service Token")
@click.option("--output", "-o", type=click.Path(), help="Output file path")
@click.pass_context
def template(
    ctx: click.Context,
    project: str,
    config: str,
    token: Optional[str],
    output: Optional[str]
) -> None:
    """Generate Doppler mount template."""
    logger = ctx.obj["logger"]
    
    try:
        skill = DopplerSSHSkill(
            project=project,
            config=config,
            service_token=token,
            logger=logger
        )
        
        # 生成示例模板
        template_content = skill.generate_mount_template("example-host")
        
        if output:
            Path(output).write_text(template_content)
            console.print(f"[green]Template saved to: {output}[/green]")
        else:
            console.print(template_content)
            
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.option("--config", "-c", type=click.Path(exists=True), help="Path to config.yaml")
@click.option("--project", "-p", help="Doppler project name")
@click.option("--token", "-t", envvar="DOPPLER_TOKEN", help="Doppler Service Token")
@click.pass_context
def list_secrets(
    ctx: click.Context,
    config: Optional[str],
    project: Optional[str],
    token: Optional[str]
) -> None:
    """List Doppler secrets (names only, values hidden)."""
    logger = ctx.obj["logger"]
    
    try:
        # 从配置或参数获取项目名
        if config:
            doppler_cfg = DopplerConfig.from_yaml(config)
            project = project or doppler_cfg.project
            token = token or doppler_cfg.service_token
        
        if not project:
            console.print("[red]Error: Project name required[/red]")
            sys.exit(1)
        
        skill = DopplerSSHSkill(
            project=project,
            config="dev",
            service_token=token,
            logger=logger
        )
        
        with skill:
            secrets = skill.client.get_secrets()
            
            # 显示表格
            table = Table(title=f"Doppler Secrets for {project}")
            table.add_column("Name", style="cyan")
            table.add_column("Value", style="dim")
            
            for name in sorted(secrets.keys()):
                # 只显示名称，值脱敏
                table.add_row(name, "***")
            
            console.print(table)
            console.print(f"\nTotal: {len(secrets)} secrets")
            
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.option("--config", "-c", type=click.Path(exists=True), help="Path to config.yaml")
@click.pass_context
def stats(ctx: click.Context, config: Optional[str]) -> None:
    """Show cache statistics."""
    logger = ctx.obj["logger"]
    
    try:
        if config:
            skill = DopplerSSHSkill.from_config(config, logger=logger)
        else:
            console.print("[red]Error: Config file required[/red]")
            sys.exit(1)
        
        stats = skill.get_cache_stats()
        
        console.print("[blue]Cache Statistics:[/blue]")
        for key, value in stats.items():
            console.print(f"  {key}: {value}")
            
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


def main() -> None:
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
