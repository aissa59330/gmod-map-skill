# Photos automatiques en jeu (addon local or_photos, retiré à la fin). Lance une instance SÉPARÉE de Gmod (-multirun)
# en solo fenêtré, attend data/or_photos/done.txt, copie les JPG dans shots\<Tag>, ferme UNIQUEMENT l'instance lancée ici.
# Usage : tools\photos_jeu.ps1 -Tag iter_15_jeu
param([string]$Tag = "jeu", [int]$Timeout = 600, [string]$Cmd = "")   # -Cmd : commandes client de diagnostic (solo local), ex. "mat_fullbright 1"
$ErrorActionPreference = "Stop"
$Map = "oricon_test"
$Root = Split-Path -Parent $PSScriptRoot
$G = "C:\Program Files (x86)\Steam\steamapps\common\GarrysMod"
$exe = "$G\bin\win64\gmod.exe"
$Out = Join-Path $Root "shots\$Tag"
New-Item -ItemType Directory -Force $Out | Out-Null
$addon = "$G\garrysmod\addons\or_photos"
if (Test-Path $addon) { Remove-Item $addon -Recurse -Force }
Copy-Item (Join-Path $Root "addons\or_photos") $addon -Recurse
$data = "$G\garrysmod\data\or_photos"
if (Test-Path $data) { Remove-Item $data -Recurse -Force }
if ($Cmd) { New-Item -ItemType Directory -Force $data | Out-Null; Set-Content "$data\cmd.txt" $Cmd -Encoding ascii }
$p = Start-Process -FilePath $exe -ArgumentList "-multirun -windowed -w 1600 -h 900 -novid +maxplayers 1 +r_drawviewmodel 0 +map $Map" -WorkingDirectory "$G\bin\win64" -PassThru
Write-Host "Gmod lance (PID $($p.Id))"
try {
    $deadline = (Get-Date).AddSeconds($Timeout)
    while ((Get-Date) -lt $deadline -and -not $p.HasExited) {
        Start-Sleep -Seconds 5
        if (Test-Path "$data\done.txt") { break }
    }
    Write-Host "fini : exited=$($p.HasExited) done=$(Test-Path "$data\done.txt")"
} finally {
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }      # uniquement l'instance lancée ici
    Start-Sleep -Seconds 3
    if (Test-Path $data) { Copy-Item "$data\*" $Out -Force; Remove-Item $data -Recurse -Force }
    if (Test-Path $addon) { Remove-Item $addon -Recurse -Force }
}
(Get-ChildItem $Out -Filter "*.jpg").Count
