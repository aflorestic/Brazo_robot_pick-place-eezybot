# Ejecuta la simulacion sin ventana y comprueba los ciclos de la demo (cubo de A a B y de vuelta).
param([int]$ciclos = 2)
# Uso:  powershell -ExecutionPolicy Bypass -File tools\probar.ps1
$mundo = Join-Path $PSScriptRoot "..\worlds\eezybotarm.wbt"
$webots = "C:\Program Files\Webots\msys64\mingw64\bin\webots.exe"
$trabajo = Start-Job {
    param($webots, $mundo, $ciclos)
    $env:EEZY_PRUEBA = "1"; $env:EEZY_CICLOS = $ciclos
    & $webots --batch --mode=fast --minimize --no-rendering --stdout --stderr $mundo 2>&1
} -ArgumentList $webots, $mundo, $ciclos
if (-not (Wait-Job $trabajo -Timeout 300)) { Write-Output "TIEMPO AGOTADO"; Stop-Job $trabajo }
Receive-Job $trabajo | Where-Object { $_ -notmatch "clipboard" }
