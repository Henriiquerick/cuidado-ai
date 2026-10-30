function New-AlphaAdminDsn {
    param(
        [Parameter(Mandatory)][string]$ProjectRef,
        [Parameter(Mandatory)][string]$PoolHost,
        [Parameter(Mandatory)][Security.SecureString]$Password,
        [Parameter(Mandatory)][string]$SslRootCert
    )
    if ($ProjectRef -notmatch '^[a-z0-9]{20}$') { throw 'Invalid project reference.' }
    if ($PoolHost -notmatch '^[a-z0-9.-]+\.pooler\.supabase\.com$') { throw 'Expected a Session Pooler hostname, not a URL.' }
    if ($Password.Length -eq 0) { throw 'Empty password.' }
    $poolUser = 'postgres.' + $ProjectRef
    $credential = [System.Management.Automation.PSCredential]::new($poolUser, $Password)
    try {
        $encodedUser = [Uri]::EscapeDataString($credential.UserName)
        $encodedPassword = [Uri]::EscapeDataString($credential.GetNetworkCredential().Password)
        $encodedRoot = [Uri]::EscapeDataString($SslRootCert)
        return "postgresql://${encodedUser}:${encodedPassword}@${PoolHost}:5432/postgres?sslmode=verify-full&sslrootcert=${encodedRoot}"
    } finally {
        $encodedPassword = $null
        $credential = $null
    }
}

function Set-AlphaAdminDsnCertificate {
    param([Parameter(Mandatory)][string]$Dsn, [Parameter(Mandatory)][string]$SslRootCert)
    try {
        $uri = [UriBuilder]::new($Dsn)
        if ($uri.Scheme -ne 'postgresql' -or $uri.Fragment) { throw 'Invalid URI' }
        # Only rewrite TLS parameters. Reject unrelated query options rather
        # than silently dropping session or connection settings.
        $parts = @($uri.Query.TrimStart('?') -split '&' | Where-Object { $_ })
        foreach ($part in $parts) {
            if (($part -split '=', 2)[0] -notin @('sslmode', 'sslrootcert')) { throw 'Unexpected option' }
        }
        $uri.Query = 'sslmode=verify-full&sslrootcert=' + [Uri]::EscapeDataString($SslRootCert)
        return $uri.Uri.AbsoluteUri
    } catch {
        throw 'Saved connection URI could not be updated safely. Run interactive setup; connection not saved.'
    }
}
