$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$EnvFile = Join-Path $RepoRoot ".env"
if (Test-Path $EnvFile) {
    foreach ($line in Get-Content $EnvFile -Encoding utf8) {
        $s = $line.Trim()
        if (-not $s -or $s.StartsWith("#") -or -not $s.Contains("=")) { continue }
        $k, $v = $s.Split("=", 2)
        $k = $k.Trim()
        $v = $v.Trim().Trim('"').Trim("'")
        if ($k -and -not [System.Environment]::GetEnvironmentVariable($k, "Process")) {
            [System.Environment]::SetEnvironmentVariable($k, $v, "Process")
        }
    }
}

if (-not $env:ZP_MODE) { $env:ZP_MODE = "send" }
if (-not $env:WORKER) { $env:WORKER = "zepto" }
$env:PYTHONIOENCODING = "utf-8"

$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$Py = if (Test-Path $VenvPy) { $VenvPy } else { "python" }
& $Py -u zepto\zepto_scan.py @args
