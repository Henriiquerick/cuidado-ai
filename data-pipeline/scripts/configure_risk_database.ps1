# Configure the authorized local development connection without exposing secrets.
param(
    [string]$DatabaseUser = 'postgres'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$pipelineRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $pipelineRoot '.venv-spatial\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Python environment not found: data-pipeline/.venv-spatial.'
}

$previousProcessConnection = [Environment]::GetEnvironmentVariable('RISK_DATABASE_URL', 'Process')
$pgSecret = $null
$pgCredential = $null
$pgEncoded = $null
$pgConnection = $null

try {
    $pgSecret = Read-Host "Senha do usuario PostgreSQL $DatabaseUser (digitacao oculta)" -AsSecureString
    if ($null -eq $pgSecret -or $pgSecret.Length -eq 0) {
        throw 'Senha vazia. Nenhuma configuracao foi salva.'
    }
    $pgCredential = [PSCredential]::new($DatabaseUser, $pgSecret)
    $pgEncoded = [Uri]::EscapeDataString($pgCredential.GetNetworkCredential().Password)
    $pgUserEncoded = [Uri]::EscapeDataString($DatabaseUser)
    $pgConnection = "postgresql://${pgUserEncoded}:${pgEncoded}@localhost:5432/postgres"
    [Environment]::SetEnvironmentVariable('RISK_DATABASE_URL', $pgConnection, 'Process')

    @'
import os
import sys
import psycopg

try:
    with psycopg.connect(os.environ['RISK_DATABASE_URL'], connect_timeout=5, autocommit=True):
        pass
except psycopg.Error:
    print('Conexao recusada ou indisponivel. Confira usuario, senha e PostgreSQL em localhost:5432. Nenhuma configuracao foi salva.')
    sys.exit(1)
'@ | & $pythonPath -
    if ($LASTEXITCODE -ne 0) {
        throw 'Validacao da conexao falhou; a variavel do usuario nao foi alterada.'
    }
    [Environment]::SetEnvironmentVariable('RISK_DATABASE_URL', $pgConnection, 'User')
    Write-Host 'Conexao validada. RISK_DATABASE_URL salva no ambiente do usuario. Pode avisar: configurado.'
}
finally {
    [Environment]::SetEnvironmentVariable('RISK_DATABASE_URL', $previousProcessConnection, 'Process')
    $pgCredential = $null
    $pgEncoded = $null
    $pgConnection = $null
    if ($null -ne $pgSecret) {
        $pgSecret.Dispose()
    }
}
