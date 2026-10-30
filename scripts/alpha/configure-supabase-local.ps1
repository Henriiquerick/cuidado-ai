# Interactive local setup. Never paste database passwords or URLs into chat.
[CmdletBinding()]
param([string]$SslRootCert, [switch]$UseSavedConnection)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'config.json') -Raw | ConvertFrom-Json
$projectRef = $config.supabase.project_ref
if ($projectRef -ne 'mfhwvdpowqmhypugaplr') { throw 'Unexpected Alpha project.' }
if (-not $SslRootCert) { $SslRootCert = Join-Path $repoRoot 'data-pipeline/local/certs/prod-ca-2021.crt' }
if ($SslRootCert -eq 'system' -or -not (Test-Path -LiteralPath $SslRootCert -PathType Leaf)) {
    throw 'An explicit local CA certificate file is required. Connection not saved.'
}
$SslRootCert = (Resolve-Path -LiteralPath $SslRootCert).Path
. (Join-Path $PSScriptRoot 'supabase-connection.ps1')
$python = Join-Path $repoRoot 'data-pipeline/.venv-spatial/Scripts/python.exe'
$previousProcessDsn = $env:RISK_ALPHA_ADMIN_DSN
try {
    if ($UseSavedConnection) {
        $env:RISK_ALPHA_ADMIN_DSN = [Environment]::GetEnvironmentVariable('RISK_ALPHA_ADMIN_DSN', 'User')
        if (-not $env:RISK_ALPHA_ADMIN_DSN) { throw 'No saved Alpha connection. Run interactively to enter the password locally.' }
        $env:RISK_ALPHA_ADMIN_DSN = Set-AlphaAdminDsnCertificate -Dsn $env:RISK_ALPHA_ADMIN_DSN -SslRootCert $SslRootCert
    } else {
        $poolHost = (Read-Host 'Supabase Connect > Session pooler: hostname only').Trim()
        $secret = Read-Host 'Alpha database password (hidden)' -AsSecureString
        $env:RISK_ALPHA_ADMIN_DSN = New-AlphaAdminDsn -ProjectRef $projectRef -PoolHost $poolHost -Password $secret -SslRootCert $SslRootCert
    }
    & $python (Join-Path $PSScriptRoot 'validate_supabase_connection.py')
    $validationExitCode = $LASTEXITCODE
    if ($validationExitCode -ne 0) { throw "Validator exited with code $validationExitCode. Connection not saved." }
    [Environment]::SetEnvironmentVariable('RISK_ALPHA_ADMIN_DSN', $env:RISK_ALPHA_ADMIN_DSN, 'User')
    Write-Output 'Saved in your Windows user environment for the offline loader only. Not in Git, mobile, EAS or runtime.'
} finally {
    $secret = $null
    if ($null -eq $previousProcessDsn) { Remove-Item Env:RISK_ALPHA_ADMIN_DSN -ErrorAction SilentlyContinue }
    else { $env:RISK_ALPHA_ADMIN_DSN = $previousProcessDsn }
    $previousProcessDsn = $null
}
