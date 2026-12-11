[CmdletBinding()]
param([ValidateRange(0, 65535)][int]$Port = 0)

& (Join-Path $PSScriptRoot 'acceptance.ps1') -Mode Phase5 -Port $Port
exit $LASTEXITCODE
