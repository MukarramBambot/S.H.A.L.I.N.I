param(
    [Parameter(Mandatory=$true)][string]$VenvPath,
    [Parameter(Mandatory=$true)][string]$Wheelhouse,
    [string]$PythonExe = 'python',
    [switch]$WithTests
)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
if (Test-Path -LiteralPath $VenvPath) { throw 'Environment path exists; preserve it and choose a new path.' }
if (-not (Test-Path -LiteralPath $Wheelhouse -PathType Container)) { throw 'Reviewed wheelhouse is missing.' }
$target = & $PythonExe -I -c 'import sys,platform,json;print(json.dumps([list(sys.version_info[:3]),sys.platform,platform.machine(),platform.python_implementation()]))'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect Python.' }
$targetInfo = $target | ConvertFrom-Json
if (($targetInfo[0] -join '.') -ne '3.14.4' -or $targetInfo[1] -ne 'win32' -or $targetInfo[2] -notin @('AMD64','x86_64') -or $targetInfo[3] -ne 'CPython') {
    throw 'This lock is verified only for CPython3.14.4 Windows AMD64. Use a separately validated target lock.'
}
& $PythonExe -I -m venv $VenvPath
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed; inspect the newly created directory.' }
$venvPython = Join-Path $VenvPath 'Scripts/python.exe'
$lockRoot = Join-Path $repoRoot 'requirements/locks'
& $venvPython -I -m pip --isolated install --no-index --find-links $Wheelhouse --require-hashes --only-binary=:all: --no-deps -r (Join-Path $lockRoot 'bootstrap-win-amd64-py314.lock')
if ($LASTEXITCODE -ne 0) { throw 'Installer bootstrap failed.' }
$profile = if ($WithTests) { 'brain-dev' } else { 'brain-core' }
& $venvPython -I -m pip --isolated install --no-index --find-links $Wheelhouse --require-hashes --only-binary=:all: -r (Join-Path $lockRoot ($profile + '-win-amd64-py314.lock'))
if ($LASTEXITCODE -ne 0) { throw 'Hashed profile installation failed.' }
& $venvPython -I -m pip --isolated check
if ($LASTEXITCODE -ne 0) { throw 'Installed dependency graph is inconsistent.' }
Write-Output ('Created isolated ' + $profile + ' environment: ' + $VenvPath)
