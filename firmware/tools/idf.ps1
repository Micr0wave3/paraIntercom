# Runs the ESP-IDF activation script, then idf.py with the given arguments.
# Override the activation script with the IDF_ACTIVATE environment variable.
$activate = $env:IDF_ACTIVATE
if (-not $activate) {
    $activate = (Get-ChildItem 'C:\Espressif\tools\Microsoft.v5*.PowerShell_profile.ps1' |
        Sort-Object Name | Select-Object -Last 1).FullName
}
if (-not $activate -or -not (Test-Path $activate)) {
    Write-Error 'ESP-IDF activation script not found; set IDF_ACTIVATE.'
    exit 1
}
# idf.py refuses to run under MSys/Mingw shells (e.g. Git Bash).
Remove-Item Env:MSYSTEM -ErrorAction SilentlyContinue
. $activate
# Cap parallel build jobs (the PC overheats at full thread count).
if (-not $env:IDF_PY_BUILD_JOBS) { $env:IDF_PY_BUILD_JOBS = '8' }
idf.py @args
exit $LASTEXITCODE
