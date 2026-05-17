#!/usr/bin/env pwsh
# VeoCrew task runner. Usage: ./tasks.ps1 <command>
# All Python commands run inside backend/.venv via `uv run` — never system-wide.

param(
    [Parameter(Position = 0)]
    [ValidateSet('setup', 'up', 'down', 'worker', 'api', 'test', 'lint', 'typecheck', 'check', 'ngrok')]
    [string]$Command = 'check'
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Backend = Join-Path $Root 'backend'
$Infra = Join-Path $Root 'infra'

function Invoke-Backend([scriptblock]$Action) {
    Push-Location $Backend
    try { & $Action } finally { Pop-Location }
}

switch ($Command) {
    'setup' {
        Invoke-Backend { uv venv; uv sync }
    }
    'up' {
        docker compose -f (Join-Path $Infra 'docker-compose.yml') up -d
    }
    'down' {
        docker compose -f (Join-Path $Infra 'docker-compose.yml') down
    }
    'worker' {
        Invoke-Backend { uv run python -m veocrew.workflows.worker }
    }
    'api' {
        Invoke-Backend { uv run uvicorn veocrew.api.main:app --reload --port 8000 }
    }
    'test' {
        Invoke-Backend { uv run pytest }
    }
    'lint' {
        Invoke-Backend { uv run ruff check src tests; uv run ruff format --check src tests }
    }
    'typecheck' {
        Invoke-Backend { uv run mypy }
    }
    'check' {
        Invoke-Backend {
            uv run ruff check src tests
            uv run mypy
            uv run pytest
        }
    }
    'ngrok' {
        ngrok http 8000
    }
}
