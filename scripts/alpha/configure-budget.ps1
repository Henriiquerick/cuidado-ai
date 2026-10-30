# Only budgets/alerts. Does not deploy services, enable paid addons or change plans.
[CmdletBinding()]
param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$cloudCli = Join-Path $repoRoot 'data-pipeline/local/tools/google-cloud-sdk/bin/gcloud.cmd'
$env:CLOUDSDK_PYTHON = Join-Path $repoRoot 'data-pipeline/.venv-spatial/Scripts/python.exe'
$env:CLOUDSDK_CORE_DISABLE_USAGE_REPORTING = 'true'
$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'config.json') -Raw | ConvertFrom-Json
function Invoke-CloudJson([string[]]$Arguments) {
    if ($Arguments.Count -gt 1 -and $Arguments[1] -eq 'budgets') {
        $Arguments += "--billing-project=$($config.project_id)"
    }
    $ErrorActionPreference = 'Continue'
    $result = & $cloudCli @Arguments '--format=json' '--quiet' 2>$null
    $commandExit = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($commandExit -ne 0) { throw 'Google Cloud command failed; inspect access/API status locally. No budget is confirmed by this script.' }
    return ($result -join "`n") | ConvertFrom-Json
}
$billing = Invoke-CloudJson @('billing', 'projects', 'describe', $config.project_id)
if (-not $billing.billingAccountName) {
    throw 'No linked billing account. No billing account will be attached automatically.'
}
$billingAccount = $billing.billingAccountName -replace '^billingAccounts/', ''
$account = Invoke-CloudJson @('billing', 'accounts', 'describe', $billingAccount)
if (-not $account.open) {
    throw 'Linked billing account is closed. Review Billing in the console; this script will not reopen or replace it.'
}
if ($account.currencyCode -ne 'BRL') {
    throw 'BRL billing currency could not be confirmed. Configure the alert manually in Billing > Budgets and alerts; do not assume a currency conversion.'
}
$name = 'cuidado-ai-alpha-preventivo'
$existing = @(Invoke-CloudJson @('billing', 'budgets', 'list', "--billing-account=$billingAccount")) |
    Where-Object { $_.displayName -eq $name }
if ($existing) {
    # Fail closed: do not duplicate or silently overwrite an existing budget.
    Write-Output 'A budget with this name already exists. Review scope, BRL 10 amount, monthly period, 50/80/100 thresholds and default recipients in Billing. No change made.'
    exit 0
}
if (-not $Apply) {
    Write-Output 'Ready: monthly BRL 10 alerts for cuidado-ai; default billing recipients; thresholds 50/80/100 percent. No budget created. Use -Apply to execute.'
    exit 0
}
$arguments = @('billing', 'budgets', 'create', "--billing-account=$billingAccount",
    "--display-name=$name", '--budget-amount=10BRL', '--calendar-period=month',
    "--filter-projects=projects/$($config.project_id)", '--credit-types-treatment=exclude-all-credits',
    '--threshold-rule=percent=0.50', '--threshold-rule=percent=0.80', '--threshold-rule=percent=1.0')
$created = Invoke-CloudJson $arguments
if (-not $created.name) { throw 'Budget creation could not be verified.' }
Write-Output 'Monthly BRL 10 preventive budget created with default billing recipients. This alert does not block charges; usage is measured before credits.'
