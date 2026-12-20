$ErrorActionPreference = 'Stop'
$projectDirectory = $PSScriptRoot
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
$npmExecutable = (Get-Command npm.cmd -ErrorAction Stop).Source
$frontendDirectory = Join-Path $projectDirectory 'frontend'
if (-not (Test-Path -LiteralPath $pythonExecutable)) { throw 'Create .venv and install Python dependencies first.' }
Push-Location -LiteralPath $projectDirectory
try {
    $apiProcess = Start-Process -FilePath $pythonExecutable -ArgumentList '-m','uvicorn','quantumready.api:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $projectDirectory -WindowStyle Hidden -PassThru
    try {
        Push-Location -LiteralPath $frontendDirectory
        try { & $npmExecutable run dev } finally { Pop-Location }
    }
    finally {
        if ($apiProcess -and -not $apiProcess.HasExited) { Stop-Process -Id $apiProcess.Id -Force }
    }
}
finally { Pop-Location }
