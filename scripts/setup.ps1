param([switch]$IncludeDev)
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDir
$env:PYTHONUTF8 = '1'
$env:UV_CACHE_DIR = Join-Path $projectDir '.uv-cache'

$uvCommand = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCommand) {
    $uvExe = $uvCommand.Source
} else {
    $runtimeDir = Join-Path $projectDir '.runtime'
    New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null
    $uvExe = Join-Path $runtimeDir 'uv.exe'
    if (-not (Test-Path -LiteralPath $uvExe)) {
        $archivePath = Join-Path $runtimeDir 'uv-bootstrap.zip'
        Write-Host 'Downloading uv for Windows (first setup only)...'
        Invoke-WebRequest -Uri 'https://github.com/astral-sh/uv/releases/download/0.12.9/uv-x86_64-pc-windows-msvc.zip' -OutFile $archivePath -UseBasicParsing
        Expand-Archive -LiteralPath $archivePath -DestinationPath $runtimeDir -Force
    }
}
$pythonExe = Join-Path $projectDir '.venv\Scripts\python.exe'
$pythonTarget = '3.12'
if (Test-Path -LiteralPath $pythonExe) {
    & $pythonExe -c "import sys; sys.exit(0 if sys.platform == 'win32' and sys.version_info[:2] == (3,12) else 1)"
    if ($LASTEXITCODE -eq 0) { $pythonTarget = $pythonExe }
}
if ($pythonTarget -eq '3.12') {
    $managedPython = & $uvExe python find --managed-python --no-python-downloads 3.12 2>$null
    if ($LASTEXITCODE -eq 0 -and $managedPython) { $pythonTarget = $managedPython.Trim() }
}
$env:UV_PYTHON_INSTALL_DIR = Join-Path $projectDir '.runtime\python'
$env:UV_PYTHON_BIN_DIR = Join-Path $projectDir '.runtime\bin'
Write-Host 'Preparing native CPython 3.12 and locked dependencies...'
$syncArgs = @('sync', '--frozen', '--group', 'test', '--python', $pythonTarget)
if ($pythonTarget -eq '3.12') { $syncArgs += '--managed-python' }
if (-not $IncludeDev) { $syncArgs += '--no-dev' }
& $uvExe @syncArgs
if ($LASTEXITCODE -ne 0) { throw 'uv sync failed.' }
& $pythonExe tools/fetch_viewer.py
if ($LASTEXITCODE -ne 0) { throw 'BPMN viewer setup failed.' }
$nodeCommand = Get-Command node -ErrorAction SilentlyContinue
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $nodeCommand -or -not $npmCommand) { throw 'Install Node.js 24 LTS, then run setup.cmd again. Node is needed for the first build only.' }
Push-Location -LiteralPath (Join-Path $projectDir 'frontend')
try {
    & $npmCommand.Source ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    & $npmCommand.Source run build
    if ($LASTEXITCODE -ne 0) { throw 'Website build failed.' }
    & $npmCommand.Source test
    if ($LASTEXITCODE -ne 0) { throw 'Frontend tests failed.' }
} finally { Pop-Location }
& $pythonExe -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
Write-Host 'Setup and tests completed. Start the website using start.cmd. Map background needs Internet; simulation and stored routes run locally.'
