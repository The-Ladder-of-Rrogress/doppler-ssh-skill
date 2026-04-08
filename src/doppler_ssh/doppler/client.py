"""Doppler API client for SSH Skill."""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

import httpx

from doppler_ssh.core.security import SecurityManager, SecurityError


class DopplerError(Exception):
    """Doppler API 错误."""
    pass


class DopplerAuthError(DopplerError):
    """Doppler 认证错误."""
    pass


class DopplerNotFoundError(DopplerError):
    """Doppler 资源未找到."""
    pass


class DopplerClient:
    """
    Doppler API 客户端.
    
    提供与 Doppler API 的交互，支持:
    - Service Token 认证
    - Secrets 获取
    - 项目/配置管理
    
    示例:
        >>> client = DopplerClient("dp.st.xxx")
        >>> secret = client.get_secret("SSHMCP_HOST_PROD_PASSWORD")
        >>> print(secret)
        'secret123'
    """
    
    DEFAULT_API_HOST = "https://api.doppler.com"
    DEFAULT_TIMEOUT = 30
    
    def __init__(
        self,
        token: Optional[str] = None,
        api_host: Optional[str] = None,
        timeout: int = DEFAULT_TIMEOUT,
        project: Optional[str] = None,
        config: Optional[str] = None
    ):
        """
        初始化 Doppler 客户端.
        
        Args:
            token: Doppler Service Token，如未提供则从 DOPPLER_TOKEN 环境变量读取
            api_host: Doppler API 地址
            timeout: 请求超时时间（秒）
            project: 默认项目名
            config: 默认配置名
            
        Raises:
            ValueError: 如果 token 未提供且环境变量也不存在
        """
        self.token = token or os.getenv("DOPPLER_TOKEN")
        self.api_host = api_host or self.DEFAULT_API_HOST
        self.timeout = timeout
        self.project = project
        self.config = config
        
        self.security = SecurityManager()
        self.logger = logging.getLogger(__name__)
        
        # 验证 token
        if not self.token:
            raise ValueError(
                "Doppler token is required. "
                "Provide it as an argument or set DOPPLER_TOKEN environment variable."
            )
        
        # 验证 token 类型（警告 Personal Token）
        try:
            token_type = self.security.validate_token_type(self.token)
            self.logger.info(f"Using Doppler {token_type}")
        except SecurityWarning as e:
            self.logger.warning(str(e))
        
        # 初始化 HTTP 客户端
        self._client = httpx.Client(
            base_url=self.api_host,
            headers=self._get_headers(),
            timeout=self.timeout
        )
    
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头."""
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "User-Agent": "doppler-ssh-skill/2.0.0"
        }
    
    def _handle_error(self, response: httpx.Response) -> None:
        """处理 API 错误."""
        if response.status_code == 401:
            raise DopplerAuthError("Invalid Doppler token")
        elif response.status_code == 404:
            raise DopplerNotFoundError(f"Resource not found: {response.url}")
        elif response.status_code >= 400:
            try:
                error_data = response.json()
                message = error_data.get("message", "Unknown error")
            except:
                message = response.text or "Unknown error"
            
            raise DopplerError(f"Doppler API error ({response.status_code}): {message}")
    
    def get_secret(
        self,
        name: str,
        project: Optional[str] = None,
        config: Optional[str] = None
    ) -> Optional[str]:
        """
        获取单个 secret 值.
        
        Args:
            name: Secret 名称
            project: 项目名（覆盖默认值）
            config: 配置名（覆盖默认值）
            
        Returns:
            Secret 值，如果不存在则返回 None
            
        Raises:
            DopplerAuthError: 认证失败
            DopplerError: API 错误
        """
        project = project or self.project
        config = config or self.config
        
        if not project or not config:
            raise ValueError("Project and config are required")
        
        # 验证 secret 名称安全
        try:
            self.security.validate_secret_name(name)
        except SecurityError as e:
            self.logger.error(f"Security validation failed: {e}")
            raise
        
        try:
            response = self._client.get(
                "/v3/configs/config/secret",
                params={
                    "project": project,
                    "config": config,
                    "name": name
                }
            )
            
            if response.status_code == 404:
                return None
            
            self._handle_error(response)
            
            data = response.json()
            value = data.get("value", {}).get("raw")
            
            # 记录访问（审计）
            self.security.log_access(
                host_name=project,
                secret_type=name
            )
            
            return value
            
        except httpx.TimeoutException:
            self.logger.error(f"Timeout fetching secret: {name}")
            raise DopplerError(f"Request timeout after {self.timeout}s")
        except httpx.RequestError as e:
            self.logger.error(f"Request error: {e}")
            raise DopplerError(f"Request failed: {e}")
    
    def get_secrets(
        self,
        project: Optional[str] = None,
        config: Optional[str] = None
    ) -> Dict[str, str]:
        """
        获取所有 secrets.
        
        Args:
            project: 项目名（覆盖默认值）
            config: 配置名（覆盖默认值）
            
        Returns:
            {secret_name: secret_value} 字典
        """
        project = project or self.project
        config = config or self.config
        
        if not project or not config:
            raise ValueError("Project and config are required")
        
        try:
            response = self._client.get(
                "/v3/configs/config/secrets",
                params={
                    "project": project,
                    "config": config
                }
            )
            
            self._handle_error(response)
            
            data = response.json()
            secrets = {}
            
            for name, secret_data in data.get("secrets", {}).items():
                raw_value = secret_data.get("raw")
                if raw_value is not None:
                    secrets[name] = raw_value
            
            return secrets
            
        except httpx.RequestError as e:
            self.logger.error(f"Request error: {e}")
            raise DopplerError(f"Request failed: {e}")
    
    def list_projects(self) -> List[Dict[str, Any]]:
        """
        列出所有项目.
        
        Returns:
            项目列表
        """
        try:
            response = self._client.get("/v3/projects")
            self._handle_error(response)
            
            data = response.json()
            return data.get("projects", [])
            
        except httpx.RequestError as e:
            self.logger.error(f"Request error: {e}")
            raise DopplerError(f"Request failed: {e}")
    
    def list_configs(
        self,
        project: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        列出项目中的所有配置.
        
        Args:
            project: 项目名（覆盖默认值）
            
        Returns:
            配置列表
        """
        project = project or self.project
        
        if not project:
            raise ValueError("Project is required")
        
        try:
            response = self._client.get(
                "/v3/configs",
                params={"project": project}
            )
            self._handle_error(response)
            
            data = response.json()
            return data.get("configs", [])
            
        except httpx.RequestError as e:
            self.logger.error(f"Request error: {e}")
            raise DopplerError(f"Request failed: {e}")
    
    def close(self) -> None:
        """关闭 HTTP 客户端."""
        self._client.close()
    
    def __enter__(self) -> "DopplerClient":
        """上下文管理器入口."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """上下文管理器退出."""
        self.close()
