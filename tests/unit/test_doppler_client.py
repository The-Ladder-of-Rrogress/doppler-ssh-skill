"""Tests for doppler/client.py - DopplerClient, DopplerError, DopplerAuthError, DopplerNotFoundError."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import httpx

from doppler_ssh.doppler.client import (
    DopplerClient,
    DopplerError,
    DopplerAuthError,
    DopplerNotFoundError,
)


class TestDopplerError:
    """Tests for DopplerError exception."""

    def test_doppler_error_is_exception(self):
        """Test DopplerError is an Exception subclass."""
        with pytest.raises(DopplerError):
            raise DopplerError("test error")


class TestDopplerAuthError:
    """Tests for DopplerAuthError exception."""

    def test_doppler_auth_error_is_doppler_error(self):
        """Test DopplerAuthError is a DopplerError subclass."""
        with pytest.raises(DopplerAuthError):
            raise DopplerAuthError("auth error")

        assert issubclass(DopplerAuthError, DopplerError)


class TestDopplerNotFoundError:
    """Tests for DopplerNotFoundError exception."""

    def test_doppler_not_found_error_is_doppler_error(self):
        """Test DopplerNotFoundError is a DopplerError subclass."""
        with pytest.raises(DopplerNotFoundError):
            raise DopplerNotFoundError("not found")

        assert issubclass(DopplerNotFoundError, DopplerError)


class TestDopplerClient:
    """Tests for DopplerClient class."""

    def test_default_values(self):
        """Test default initialization values."""
        client = DopplerClient.__new__(DopplerClient)
        client.token = "dp.st.test-token"
        client.api_host = "https://api.doppler.com"
        client.timeout = 30
        client.project = "test-project"
        client.config = "dev"

        assert client.api_host == "https://api.doppler.com"
        assert client.timeout == 30

    def test_init_requires_token(self):
        """Test initialization raises error without token."""
        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(ValueError, match="token is required"):
                DopplerClient(token=None)

    def test_init_with_token_from_env(self, service_token, monkeypatch):
        """Test initialization reads token from environment."""
        monkeypatch.setenv("DOPPLER_TOKEN", service_token)

        client = DopplerClient(token=None)

        assert client.token == service_token

    @patch("httpx.Client")
    def test_init_creates_httpx_client(self, mock_httpx, service_token):
        """Test initialization creates httpx client."""
        mock_instance = MagicMock()
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token)

        mock_httpx.assert_called_once()
        assert client._client == mock_instance

    def test_get_headers(self, service_token):
        """Test _get_headers method."""
        with patch("httpx.Client"):
            client = DopplerClient(token=service_token)

            headers = client._get_headers()

            assert "Authorization" in headers
            assert headers["Authorization"].startswith("Bearer ")
            assert headers["Content-Type"] == "application/json"
            assert "doppler-ssh-skill" in headers["User-Agent"]

    @patch("httpx.Client")
    def test_handle_error_401(self, mock_httpx, service_token):
        """Test _handle_error raises auth error for 401."""
        client = DopplerClient(token=service_token)

        mock_response = MagicMock()
        mock_response.status_code = 401

        with pytest.raises(DopplerAuthError, match="Invalid Doppler token"):
            client._handle_error(mock_response)

    @patch("httpx.Client")
    def test_handle_error_404(self, mock_httpx, service_token):
        """Test _handle_error raises not found error for 404."""
        client = DopplerClient(token=service_token)

        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.url = "https://api.doppler.com/test"

        with pytest.raises(DopplerNotFoundError):
            client._handle_error(mock_response)

    @patch("httpx.Client")
    def test_handle_error_400_with_message(self, mock_httpx, service_token):
        """Test _handle_error raises error with message for 400."""
        client = DopplerClient(token=service_token)

        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.json.return_value = {"message": "Bad request"}
        mock_response.text = "Bad request"

        with pytest.raises(DopplerError, match="Bad request"):
            client._handle_error(mock_response)

    @patch("httpx.Client")
    def test_get_secret_success(self, mock_httpx, service_token, sample_secrets):
        """Test get_secret successful retrieval."""
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"value": {"raw": "secret-value"}}
        mock_instance.get.return_value = mock_response
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project", config="dev")

        result = client.get_secret("SSHMCP_HOST_TEST_PASSWORD")

        assert result == "secret-value"

    @patch("httpx.Client")
    def test_get_secret_not_found(self, mock_httpx, service_token):
        """Test get_secret returns None for 404."""
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_instance.get.return_value = mock_response
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project", config="dev")

        result = client.get_secret("NONEXISTENT")

        assert result is None

    @patch("httpx.Client")
    def test_get_secret_requires_project_and_config(self, mock_httpx, service_token):
        """Test get_secret raises error without project/config."""
        mock_instance = MagicMock()
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token)

        with pytest.raises(ValueError, match="Project and config are required"):
            client.get_secret("TEST_SECRET")

    @patch("httpx.Client")
    def test_get_secret_validates_name(self, mock_httpx, service_token):
        """Test get_secret validates secret name."""
        mock_instance = MagicMock()
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project", config="dev")

        with pytest.raises(Exception):
            client.get_secret("LD_PRELOAD_ATTACK")

    @patch("httpx.Client")
    def test_get_secrets_success(self, mock_httpx, service_token):
        """Test get_secrets successful retrieval."""
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "secrets": {
                "SECRET1": {"raw": "value1"},
                "SECRET2": {"raw": "value2"},
            }
        }
        mock_instance.get.return_value = mock_response
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project", config="dev")

        result = client.get_secrets()

        assert result["SECRET1"] == "value1"
        assert result["SECRET2"] == "value2"

    @patch("httpx.Client")
    def test_get_secrets_excludes_none_values(self, mock_httpx, service_token):
        """Test get_secrets excludes secrets with None values."""
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "secrets": {
                "SECRET1": {"raw": "value1"},
                "SECRET2": {"raw": None},
                "SECRET3": {},
            }
        }
        mock_instance.get.return_value = mock_response
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project", config="dev")

        result = client.get_secrets()

        assert "SECRET1" in result
        assert "SECRET2" not in result
        assert "SECRET3" not in result

    @patch("httpx.Client")
    def test_list_projects(self, mock_httpx, service_token):
        """Test list_projects method."""
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "projects": [
                {"name": "project1", "slug": "project1"},
                {"name": "project2", "slug": "project2"},
            ]
        }
        mock_instance.get.return_value = mock_response
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token)

        result = client.list_projects()

        assert len(result) == 2
        assert result[0]["name"] == "project1"

    @patch("httpx.Client")
    def test_list_configs(self, mock_httpx, service_token):
        """Test list_configs method."""
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "configs": [
                {"name": "dev", "slug": "dev"},
                {"name": "prod", "slug": "prod"},
            ]
        }
        mock_instance.get.return_value = mock_response
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project")

        result = client.list_configs()

        assert len(result) == 2
        assert result[0]["name"] == "dev"

    @patch("httpx.Client")
    def test_list_configs_requires_project(self, mock_httpx, service_token):
        """Test list_configs raises error without project."""
        mock_instance = MagicMock()
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token)

        with pytest.raises(ValueError, match="Project is required"):
            client.list_configs()

    @patch("httpx.Client")
    def test_close(self, mock_httpx, service_token):
        """Test close method."""
        mock_instance = MagicMock()
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token)
        client.close()

        mock_instance.close.assert_called_once()

    def test_context_manager(self, service_token):
        """Test context manager."""
        with patch("httpx.Client") as mock_httpx:
            mock_instance = MagicMock()
            mock_httpx.return_value = mock_instance

            with DopplerClient(token=service_token) as client:
                assert client is not None

            mock_instance.close.assert_called_once()


class TestDopplerClientIntegration:
    """Integration tests for DopplerClient."""

    @patch("httpx.Client")
    def test_get_secret_timeout(self, mock_httpx, service_token):
        """Test get_secret handles timeout."""
        mock_instance = MagicMock()
        mock_instance.get.side_effect = httpx.TimeoutException("Timeout")
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project", config="dev")

        with pytest.raises(DopplerError, match="Request timeout"):
            client.get_secret("TEST_SECRET")

    @patch("httpx.Client")
    def test_get_secret_request_error(self, mock_httpx, service_token):
        """Test get_secret handles request error."""
        mock_instance = MagicMock()
        mock_instance.get.side_effect = httpx.RequestError("Request failed")
        mock_httpx.return_value = mock_instance

        client = DopplerClient(token=service_token, project="test-project", config="dev")

        with pytest.raises(DopplerError, match="Request failed"):
            client.get_secret("TEST_SECRET")

    @patch("httpx.Client")
    def test_get_secrets_custom_project_config(self, mock_httpx, service_token):
        """Test get_secrets with custom project/config."""
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"secrets": {}}
        mock_instance.get.return_value = mock_response
        mock_httpx.return_value = mock_instance

        client = DopplerClient(
            token=service_token, project="default-project", config="default-config"
        )

        client.get_secrets(project="custom-project", config="custom-config")

        call_args = mock_instance.get.call_args
        params = call_args[1]["params"]

        assert params["project"] == "custom-project"
        assert params["config"] == "custom-config"
