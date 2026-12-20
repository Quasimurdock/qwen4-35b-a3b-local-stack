$ErrorActionPreference = 'Stop'

# Resolve the Tailscale CLI from TAILSCALE_BIN or PATH.
$tailscale = $env:TAILSCALE_BIN
if (-not $tailscale) { $tailscale = 'tailscale' }
$command = Get-Command $tailscale -ErrorAction SilentlyContinue
if (-not $command) { throw 'Tailscale CLI not found. Set TAILSCALE_BIN or add tailscale to PATH.' }
$tailscale = $command.Source

& $tailscale serve --bg --https 8443 http://127.0.0.1:8790
if ($LASTEXITCODE -ne 0) { throw "tailscale serve failed with exit code $LASTEXITCODE" }

& $tailscale serve --bg --https 8444 http://127.0.0.1:8081
if ($LASTEXITCODE -ne 0) { throw "tailscale serve failed with exit code $LASTEXITCODE" }

Write-Host ''
Write-Host 'Current Serve configuration:'
& $tailscale serve status

Write-Host ''
Write-Host 'Funnel status (the probe must remain tailnet only):'
& $tailscale funnel status
