<#
.SYNOPSIS
    ReconShield Platform Safe Shutdown Script (PowerShell)
.DESCRIPTION
    Gracefully stops all running ReconShield containers including lab targets,
    preserving database records, assessment findings, and report volumes.
#>
[CmdletBinding()]
param()

$ProjectDir = $PSScriptRoot
& "$ProjectDir\start-reconshield.ps1" -Stop
exit $LASTEXITCODE
