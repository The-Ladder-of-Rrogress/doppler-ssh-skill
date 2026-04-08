#Requires -Version 5.1

<#
.SYNOPSIS
    Setup script for doppler-ssh-skill.

.DESCRIPTION
    This script sets up the doppler-ssh-skill environment on Windows.

.PARAMETER Environment
    Environment to use (default: dev)

.PARAMETER InstallPath
    Installation path (default: $env:USERPROFILE\.doppler-ssh)

.PARAMETER SkipDeps
    Skip dependency installation

.PARAMETER SkipConfig
    Skip configuration setup

.PARAMETER Verbose
    Enable verbose output

.EXAMPLE
    .\setup.ps1

.EXAMPLE
    .\setup.ps1 -Environment prod -InstallPath "C:\Program Files\doppler-ssh"
#>

[CmdletBinding()]
param(
    [string]$Environment = "dev",
    [string]$InstallPath = "$env:USERPROFILE\.doppler-ssh",
    [switch]$SkipDeps,
    [switch]$SkipConfig
)

$ErrorActionPreference = "Stop"

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "[$timestamp] $Message"
}

function Write-Error-Message {
    param([string]$Message)
    Write-Host "[ERROR] $Message" -ForegroundColor Red
    exit 1
}

function Show-Usage {
    @"
Usage: .\setup.ps1 [OPTIONS]

Options:
    -Environment <env>     Environment to use (default: dev)
    -InstallPath <path>    Install path (default: $env:USERPROFILE\.doppler-ssh)
    -SkipDeps              Skip dependency installation
    -SkipConfig            Skip configuration setup
    -Verbose                Enable verbose output
    -?                     Show this help message

Examples:
    .\setup.ps1
    .\setup.ps1 -Environment prod -InstallPath "C:\doppler-ssh"
    .\setup.ps1 -SkipDeps -SkipConfig

"@
    exit 0
}

if ($args -contains "-?" -or $args -contains "-h" -or $args -contains "--help") {
    Show-Usage
}

Write-Log "Starting setup for doppler-ssh-skill..."
Write-Log "Environment: $Environment"
Write-Log "Install path: $InstallPath"

if (-not $SkipDeps) {
    Write-Log "Installing dependencies..."

    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        Write-Error-Message "Python is required but not installed"
    }

    $pipCmd = Get-Command pip -ErrorAction SilentlyContinue
    if (-not $pipCmd) {
        Write-Error-Message "pip is required but not installed"
    }

    $pythonVersion = python --version 2>&1
    Write-Log "Using Python: $pythonVersion"

    $pipVersion = pip --version 2>&1
    Write-Log "Using pip: $pipVersion"

    try {
        pip install -q doppler-cli requests pyyaml cryptography keyring
        Write-Log "Dependencies installed successfully"
    }
    catch {
        Write-Error-Message "Failed to install dependencies: $_"
    }
}

if (-not $SkipConfig) {
    Write-Log "Setting up configuration..."

    if (-not (Test-Path $InstallPath)) {
        New-Item -ItemType Directory -Path $InstallPath -Force | Out-Null
        Write-Log "Created install directory: $InstallPath"
    }

    $configDir = Join-Path $InstallPath "config"
    if (-not (Test-Path $configDir)) {
        New-Item -ItemType Directory -Path $configDir -Force | Out-Null
    }

    $keysDir = Join-Path $InstallPath "keys"
    if (-not (Test-Path $keysDir)) {
        New-Item -ItemType Directory -Path $keysDir -Force | Out-Null
    }

    $configFile = Join-Path $configDir "settings.yaml"
    if (-not (Test-Path $configFile)) {
        @"
environment: $Environment
ssh:
  default_key: ~/.ssh/id_rsa
  known_hosts: ~/.ssh/known_hosts
doppler:
  project: doppler-ssh-skill
  config: secrets
"@ | Out-File -FilePath $configFile -Encoding UTF8

        Write-Log "Created configuration file at $configFile"
    }
    else {
        Write-Log "Configuration file already exists at $configFile"
    }

    Write-Log "Configuration setup complete"
}

Write-Log "Setup completed successfully!"
Write-Log "Run 'doppler-ssh --help' to get started"

exit 0
