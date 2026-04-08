"""Doppler file mounter for secure secret access."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Union


class DopplerMounter:
    """
    Doppler 文件挂载管理器.
    
    实现 --mount 和 --mount-max-reads 功能，提供比环境变量更安全的 secrets 访问方式.
    
    特性:
    - 使用 Linux named pipe（命名管道）
    - 进程退出后自动清理
    - 支持读取次数限制
    - 不落盘（内存安全）
    
    示例:
        >>> mounter = DopplerMounter("/run/secrets/ssh", max_reads=1)
        >>> cmd = mounter.build_command("ssh-mcp-server", "prod")
        >>> print(cmd)
        ['doppler', 'run', '--mount', '/run/secrets/ssh', '--mount-max-reads', '1', ...]
    """
    
    def __init__(
        self,
        mount_path: Union[str, Path] = "/run/secrets/ssh",
        max_reads: int = 1,
        template_path: Optional[Path] = None
    ):
        """
        初始化挂载管理器.
        
        Args:
            mount_path: 挂载点路径
            max_reads: 最大读取次数
            template_path: 可选的模板文件路径
        """
        self.mount_path = Path(mount_path)
        self.max_reads = max_reads
        self.template_path = template_path
        self._mounted = False
    
    def setup_mount(self) -> Path:
        """
        设置挂载目录.
        
        Returns:
            挂载点路径
        """
        self.mount_path.mkdir(parents=True, exist_ok=True)
        return self.mount_path
    
    def build_command(
        self,
        project: str,
        config: str,
        command: List[str],
        doppler_token: Optional[str] = None
    ) -> List[str]:
        """
        构建 doppler run 命令.
        
        Args:
            project: Doppler 项目名
            config: Doppler 配置名
            command: 要执行的命令
            doppler_token: 可选的 Service Token
            
        Returns:
            完整的命令列表
        """
        cmd = ["doppler", "run"]
        
        # 项目配置
        cmd.extend(["--project", project])
        cmd.extend(["--config", config])
        
        # 挂载选项
        cmd.extend(["--mount", str(self.mount_path)])
        cmd.extend(["--mount-max-reads", str(self.max_reads)])
        
        # 模板（如果提供）
        if self.template_path:
            cmd.extend(["--mount-template", str(self.template_path)])
        
        # Token（如果提供）
        if doppler_token:
            # 通过环境变量传递，避免命令行泄露
            os.environ["DOPPLER_TOKEN"] = doppler_token
        
        # 命令分隔符和实际命令
        cmd.append("--")
        cmd.extend(command)
        
        return cmd
    
    def run(
        self,
        project: str,
        config: str,
        command: List[str],
        doppler_token: Optional[str] = None,
        **kwargs
    ) -> subprocess.CompletedProcess:
        """
        执行 doppler run 命令.
        
        Args:
            project: Doppler 项目名
            config: Doppler 配置名
            command: 要执行的命令
            doppler_token: 可选的 Service Token
            **kwargs: 传递给 subprocess.run 的参数
            
        Returns:
            CompletedProcess 结果
        """
        self.setup_mount()
        
        cmd = self.build_command(project, config, command, doppler_token)
        
        return subprocess.run(cmd, **kwargs)
    
    def generate_template(
        self,
        secrets: Dict[str, str],
        output_path: Optional[Path] = None
    ) -> Path:
        """
        生成挂载模板文件.
        
        Args:
            secrets: {placeholder: secret_name} 字典
            output_path: 输出路径，默认创建临时文件
            
        Returns:
            模板文件路径
        """
        if output_path is None:
            output_path = Path(tempfile.mktemp(suffix=".tmpl"))
        
        # 生成模板内容
        lines = []
        for placeholder, secret_name in secrets.items():
            lines.append(f"{placeholder}={{{{.{secret_name}}}}}")
        
        output_path.write_text("\n".join(lines))
        
        return output_path
    
    def generate_ssh_key_template(
        self,
        host_name: str,
        output_path: Optional[Path] = None
    ) -> Path:
        """
        生成 SSH 私钥专用模板.
        
        Args:
            host_name: 主机名
            output_path: 输出路径
            
        Returns:
            模板文件路径
        """
        normalized = host_name.upper().replace("-", "_")
        
        secrets = {
            "PASSWORD": f"SSHMCP_HOST_{normalized}_PASSWORD",
            "KEY_PASSPHRASE": f"SSHMCP_HOST_{normalized}_KEY_PASSPHRASE",
            "SUDO_PASSWORD": f"SSHMCP_HOST_{normalized}_SUDO_PASSWORD",
            "SSH_KEY": f"SSHMCP_HOST_{normalized}_SSH_KEY",
        }
        
        return self.generate_template(secrets, output_path)
    
    def read_secret(
        self,
        host_name: str,
        secret_type: str
    ) -> Optional[str]:
        """
        从挂载点读取 secret.
        
        Args:
            host_name: 主机名
            secret_type: Secret 类型
            
        Returns:
            Secret 值，如果不存在则返回 None
        """
        normalized = host_name.upper().replace("-", "_")
        secret_path = self.mount_path / normalized / secret_type.upper()
        
        if not secret_path.exists():
            return None
        
        try:
            return secret_path.read_text().strip()
        except Exception:
            return None
    
    def read_all_secrets(self, host_name: str) -> Dict[str, str]:
        """
        读取主机的所有 secrets.
        
        Args:
            host_name: 主机名
            
        Returns:
            {secret_type: value} 字典
        """
        normalized = host_name.upper().replace("-", "_")
        host_path = self.mount_path / normalized
        
        secrets = {}
        
        if not host_path.exists():
            return secrets
        
        for secret_file in host_path.iterdir():
            if secret_file.is_file():
                try:
                    value = secret_file.read_text().strip()
                    secrets[secret_file.name.lower()] = value
                except Exception:
                    pass
        
        return secrets
    
    def cleanup(self) -> None:
        """清理挂载点."""
        # Doppler 会自动清理 named pipe
        # 这里可以添加额外的清理逻辑
        self._mounted = False
    
    def __enter__(self) -> "DopplerMounter":
        """上下文管理器入口."""
        self.setup_mount()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """上下文管理器退出."""
        self.cleanup()
