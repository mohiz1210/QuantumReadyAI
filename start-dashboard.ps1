$ErrorActionPreference = 'Stop'
$projectDirectory = $PSScriptRoot
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    throw 'Virtual environment missing. Create .venv and install the project first.'
}
Push-Location -LiteralPath $projectDirectory
try {
    & $pythonExecutable -m streamlit run dashboard.py --server.address 127.0.0.1
    if ($LASTEXITCODE -ne 0) { throw "Dashboard exited with code $LASTEXITCODE" }
}
finally {
    Pop-Location
}
