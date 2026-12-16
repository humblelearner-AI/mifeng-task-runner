param(
    [string]$Config = "config.toml",
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

& $Python -m mifeng_runner doctor --config $Config --json
exit $LASTEXITCODE
