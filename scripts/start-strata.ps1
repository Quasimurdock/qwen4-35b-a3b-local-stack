<#
.SYNOPSIS
    Start the local Qwen4-35B-A3B Strata server with the daily-driver 128K profile.

.DESCRIPTION
    Equivalent to what the probe runs when you press "启动 Qwen4":
        <python> <strata.py> serve --profile <profile> --host 127.0.0.1 --port 8081 --parallel 1

    The profile (configs/strata/profile-131072-dflash2-kvres20480.json) contains the
    tuned engine flags: --kv int8 --kv-resident 20480, --pool-affinity p-cores,
    --resident-experts, DFlash2 speculative decoding and the CPU vision reader.

    The checked-in profile uses the placeholders <STACK_ROOT> and <LOCALAPPDATA>.
    This script expands them at runtime into a temporary profile file.
#>
param(
    [string]$Profile,
    [string]$StackRoot,
    [string]$Python = (Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\python\python.exe'),
    [string]$StrataPy = (Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\strata.py'),
    [string]$BindHost = '127.0.0.1',
    [int]$Port = 8081
)

$ErrorActionPreference = 'Stop'

if (-not $StackRoot) {
    $StackRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
}
if (-not $Profile) {
    $Profile = Join-Path (Split-Path -Parent $PSScriptRoot) 'configs\strata\profile-131072-dflash2-kvres20480.json'
}

if (-not (Test-Path -LiteralPath $Python)) { throw "Python not found: $Python" }
if (-not (Test-Path -LiteralPath $StrataPy)) { throw "strata.py not found: $StrataPy" }
if (-not (Test-Path -LiteralPath $Profile)) { throw "Profile not found: $Profile" }

$profileText = Get-Content -Raw -LiteralPath $Profile
if ($profileText -match '<STACK_ROOT>|<LOCALAPPDATA>') {
    if (-not (Test-Path -LiteralPath $StackRoot)) { throw "StackRoot not found: $StackRoot (pass -StackRoot explicitly)" }
    $sep = [char[]]@([System.IO.Path]::DirectorySeparatorChar, [System.IO.Path]::AltDirectorySeparatorChar)
    $escapedRoot = $StackRoot.TrimEnd($sep).Replace('\', '\\')
    $escapedLocal = $env:LOCALAPPDATA.TrimEnd($sep).Replace('\', '\\')
    $profileText = $profileText.Replace('<STACK_ROOT>', $escapedRoot).Replace('<LOCALAPPDATA>', $escapedLocal)
    $resolvedProfile = Join-Path ([System.IO.Path]::GetTempPath()) 'qwen4-strata-profile.resolved.json'
    [System.IO.File]::WriteAllText($resolvedProfile, $profileText, [System.Text.UTF8Encoding]::new($false))
    Write-Host "Using resolved temporary profile: $resolvedProfile"
    $Profile = $resolvedProfile
}

# When Strata is opened through Tailscale Serve (https://<TAILNET_HOST>:8444),
# set STRATA_ALLOWED_HOSTS to your own MagicDNS name, otherwise Strata's
# DNS-rebinding protection answers 403 to the Tailscale Host header.
if (-not $env:STRATA_ALLOWED_HOSTS) {
    Write-Warning 'STRATA_ALLOWED_HOSTS is not set. Loopback access works; set it to your tailnet host to use Strata through Tailscale Serve.'
}

Write-Host "Starting Qwen4-35B-A3B on http://${BindHost}:${Port}/v1 ..."
& $Python $StrataPy serve --profile $Profile --host $BindHost --port $Port --parallel 1
exit $LASTEXITCODE
