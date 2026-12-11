[CmdletBinding()]
param([ValidateRange(0, 65535)][int]$Port = 0)

& (Join-Path $PSScriptRoot 'acceptance.ps1') -Mode Phase3 -Port $Port
exit $LASTEXITCODE
