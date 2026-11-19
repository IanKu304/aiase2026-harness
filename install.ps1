$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InstallerPy = Join-Path $ScriptDir "install.py"

function Test-PythonVersion {
    param(
        [string]$Exe,
        [string[]]$PrefixArgs
    )
    try {
        $ver = & $Exe @PrefixArgs -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $ver) {
            return $null
        }
        $parts = $ver.Trim().Split(".")
        $major = [int]$parts[0]
        $minor = [int]$parts[1]
        return @{ Major = $major; Minor = $minor; Version = $ver.Trim() }
    } catch {
        return $null
    }
}

$PythonExe = $null
$PythonPrefix = @()
$FoundVersion = $null

foreach ($candidate in @(
    @{ Exe = "python"; Prefix = @() },
    @{ Exe = "py"; Prefix = @("-3") }
)) {
    if (Get-Command $candidate.Exe -ErrorAction SilentlyContinue) {
        $info = Test-PythonVersion -Exe $candidate.Exe -PrefixArgs $candidate.Prefix
        if ($null -ne $info) {
            if ($info.Major -gt 3 -or ($info.Major -eq 3 -and $info.Minor -ge 10)) {
                $PythonExe = $candidate.Exe
                $PythonPrefix = $candidate.Prefix
                $FoundVersion = $info.Version
                break
            } else {
                $FoundVersion = $info.Version
            }
        }
    }
}

if (-not $PythonExe) {
    if ($FoundVersion) {
        [Console]::Error.WriteLine("[ERROR] Python 3.10+ is required (found $FoundVersion).")
    } else {
        [Console]::Error.WriteLine("[ERROR] Python 3.10+ not found. Please install Python 3.10 or newer.")
    }
    exit 1
}

& $PythonExe @PythonPrefix $InstallerPy @args
exit $LASTEXITCODE
