# Authenticode-sign a Windows binary, verify it, then prove a tampered copy fails.
# Real release: set SIGNING_PFX_BASE64 and SIGNING_PFX_PASSWORD.
# Otherwise a throwaway TEST certificate is created and trusted on this machine only,
# so run that path on a disposable CI runner, not on your laptop.
param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" |
    Sort-Object FullName | Select-Object -Last 1
if (-not $signtool) { throw 'signtool.exe not found. Install the Windows SDK.' }

$pfx = Join-Path $env:RUNNER_TEMP 'signing.pfx'
$extra = @()
$test = $null
try {
    if ($env:SIGNING_PFX_BASE64) {
        [IO.File]::WriteAllBytes($pfx, [Convert]::FromBase64String($env:SIGNING_PFX_BASE64))
        $password = $env:SIGNING_PFX_PASSWORD
        $extra = '/tr', 'http://timestamp.digicert.com', '/td', 'SHA256'
    } else {
        if (-not $env:CI) { throw 'No certificate set. The test path only runs in CI.' }
        Write-Host 'No certificate set: using a throwaway TEST certificate'
        $password = [guid]::NewGuid().ToString()
        $test = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=TEST do not trust' `
            -CertStoreLocation Cert:\CurrentUser\My -NotAfter (Get-Date).AddDays(1)
        $secure = ConvertTo-SecureString $password -AsPlainText -Force
        Export-PfxCertificate -Cert $test -FilePath $pfx -Password $secure | Out-Null
        $public = Join-Path $env:RUNNER_TEMP 'test.cer'
        Export-Certificate -Cert $test -FilePath $public | Out-Null
        Import-Certificate -FilePath $public -CertStoreLocation Cert:\LocalMachine\Root | Out-Null
    }

    & $signtool sign /fd SHA256 /f $pfx /p $password @extra $Path
    if ($LASTEXITCODE) { throw 'signing failed' }
    & $signtool verify /pa $Path
    if ($LASTEXITCODE) { throw 'verification failed' }

    $tampered = Join-Path $env:RUNNER_TEMP 'tampered.exe'
    $bytes = [IO.File]::ReadAllBytes((Resolve-Path $Path))
    $middle = [int]($bytes.Length / 2)
    $bytes[$middle] = $bytes[$middle] -bxor 0xFF
    [IO.File]::WriteAllBytes($tampered, $bytes)
    & $signtool verify /pa $tampered
    if (-not $LASTEXITCODE) { throw 'a tampered binary passed verification' }
    Write-Host 'tampered copy was rejected, as it should be'
    $global:LASTEXITCODE = 0
} finally {
    Remove-Item $pfx -ErrorAction SilentlyContinue
    if ($test) {
        Remove-Item "Cert:\LocalMachine\Root\$($test.Thumbprint)", "Cert:\CurrentUser\My\$($test.Thumbprint)" -ErrorAction SilentlyContinue
    }
}
