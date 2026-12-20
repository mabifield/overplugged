@echo off
rem Instala los plugins de Rock Band Unplugged (canciones custom + multijugador) en PPSSPP de Windows.
rem Copia "Plugins (instalar una vez).zip" (de esta carpeta) en la memstick de PPSSPP y activa en PPSSPP
rem "Plugins" y la red (la usa el multijugador). Una vez, y otra cuando haya una version nueva.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%~dp0'; $arg='%~1'; iex ((Get-Content -Raw -Encoding UTF8 -LiteralPath '%~f0') -split '#PS#')[2]"
echo.
pause
exit /b
#PS#
$ErrorActionPreference = 'Stop'
$zip = Join-Path $d 'Plugins (instalar una vez).zip'
if (-not (Test-Path -LiteralPath $zip)) { Write-Host 'No encuentro «Plugins (instalar una vez).zip» al lado de este archivo.'; return }
$cands = @()
foreach ($doc in @([Environment]::GetFolderPath('MyDocuments'), "$env:USERPROFILE\Documents", "$env:USERPROFILE\OneDrive\Documents", "$env:USERPROFILE\OneDrive\Documentos")) { if ($doc) { $cands += (Join-Path $doc 'PPSSPP') } }
$cands += "$env:USERPROFILE\PPSSPP"
foreach ($pf in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
  if (-not $pf) { continue }
  foreach ($sub in @('PPSSPP', 'Programs\PPSSPP')) {
    $t = Join-Path $pf "$sub\installed.txt"
    if (Test-Path -LiteralPath $t) { $l = (Get-Content -LiteralPath $t -TotalCount 1 -Encoding UTF8); if ($l) { $cands += $l.Trim() } }
    $cands += (Join-Path $pf "$sub\memstick")
  }
}
if ($arg) { $cands = @($arg.TrimEnd('\')) }
$ms = $cands | Where-Object { $_ -and (Test-Path -LiteralPath (Join-Path $_ 'PSP')) } | Select-Object -First 1
if (-not $ms) {
  Write-Host 'No encuentro la memstick de PPSSPP. En PPSSPP mira Ajustes > Sistema > Carpeta de la memstick.'
  $ms = (Read-Host 'Escribe o arrastra aquí esa carpeta (la que tiene dentro PSP) y pulsa Intro').Trim('" ')
  if (-not (Test-Path -LiteralPath (Join-Path $ms 'PSP'))) { Write-Host "Ahí no hay carpeta PSP: $ms"; return }
}
Write-Host "Memstick de PPSSPP: $ms"
if (Get-Process -Name 'PPSSPP*' -ErrorAction SilentlyContinue) { Write-Host 'Cierra PPSSPP antes (al cerrarse reescribe sus ajustes y se perdería el cambio).'; return }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [IO.Compression.ZipFile]::OpenRead($zip)
try {
  foreach ($e in $z.Entries) {
    if (-not $e.FullName.StartsWith('PSP/') -or $e.FullName.Contains('..') -or $e.FullName.EndsWith('/')) { continue }
    $dst = Join-Path $ms ($e.FullName -replace '/', '\')
    New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
    [IO.Compression.ZipFileExtensions]::ExtractToFile($e, $dst, $true)
    Write-Host "  copiado $($e.FullName)"
  }
} finally { $z.Dispose() }
$ini = Join-Path $ms 'PSP\SYSTEM\ppsspp.ini'
if (Test-Path -LiteralPath $ini) {
  if (-not (Test-Path -LiteralPath "$ini.antes-de-rbu")) { Copy-Item -LiteralPath $ini "$ini.antes-de-rbu" }
  $bytes = [IO.File]::ReadAllBytes($ini)
  $bom = $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
  $t = [IO.File]::ReadAllText($ini)
  $t = $t -replace '(?m)^LoadPlugins = [^\r\n]*', 'LoadPlugins = True' -replace '(?m)^EnableWlan = [^\r\n]*', 'EnableWlan = True'
  [IO.File]::WriteAllText($ini, $t, (New-Object Text.UTF8Encoding($bom)))
  if ($t -notmatch '(?m)^LoadPlugins = True') { Write-Host 'Plugins copiados, pero no veo el ajuste de plugins: en PPSSPP activa Ajustes > Sistema > Plugins (y Ajustes > Redes > WLAN).'; return }
  Write-Host 'Listo. Plugins y red activados. Abre el juego (desde el menú, no desde un estado guardado).'
} else {
  Write-Host 'Plugins copiados. No he encontrado los ajustes de PPSSPP: en PPSSPP activa Ajustes > Sistema > Plugins y Ajustes > Redes > WLAN.'
}
