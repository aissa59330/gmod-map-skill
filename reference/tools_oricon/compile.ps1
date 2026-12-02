# Compile un VMF d'Oricon : vbsp++ -> vvis++ -> vrad++ -> bspzip++ (compression), puis copie dans garrysmod\maps
# Usage : tools\compile.ps1 [-Vmf maps_src\oricon_test.vmf] [-Mode test|final] [-Cpu] [-NoCopy]
#   test  = vvis -fast + vrad -fast (itérations, jamais livré) ; final = vvis complet + vrad -final
param(
    [string]$Vmf = "maps_src\oricon_test.vmf",
    [ValidateSet("test", "final")][string]$Mode = "test",
    [switch]$Cpu,
    [switch]$NoCopy,
    [int]$Threads = 16,
    [string]$GMod = "C:\Program Files (x86)\Steam\steamapps\common\GarrysMod",
    [string]$PP = "C:\Maps\tools_pp\tools++_windows",
    [string]$Contenu = "C:\Maps\content\oricon"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$GmodGame = Join-Path $GMod "garrysmod"

# profil de compilation dans le projet (Gmod n'est pas modifié) : gameinfo + mount.cfg (contenu Cosmos extrait, non redistribué)
$Prof = Join-Path $Root "compile_game"
New-Item -ItemType Directory -Force (Join-Path $Prof "cfg") | Out-Null
Copy-Item (Join-Path $GmodGame "gameinfo.txt") $Prof -Force
"`"mountcfg`"`r`n{`r`n`t`"garrysmod`"`t`"$GmodGame`"`r`n`t`"oricon`"`t`"$Contenu`"`r`n}" |
    Out-File (Join-Path $Prof "cfg\mount.cfg") -Encoding ascii

$Name = [IO.Path]::GetFileNameWithoutExtension($Vmf)
$Build = Join-Path $Root "build"; New-Item -ItemType Directory -Force $Build | Out-Null
$Src = Join-Path $Build $Name
Copy-Item (Resolve-Path (Join-Path $Root $Vmf)) "$Src.vmf" -Force
$Logs = Join-Path $Root "logs"; New-Item -ItemType Directory -Force $Logs | Out-Null
$Log = Join-Path $Logs "compile_$Name.log"
"=== $Name $(Get-Date -Format s) mode=$Mode cpu=$Cpu" | Out-File $Log -Encoding utf8
$t = [ordered]@{}

function Run-Tool($nom, $exe, $toolArgs) {
    "`n>>> $exe $toolArgs" | Out-File $Log -Append -Encoding utf8
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $exe -ArgumentList $toolArgs -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput "$Log.tmp" -RedirectStandardError "$Log.err"
    $script:t[$nom] = [math]::Round($sw.Elapsed.TotalSeconds, 1)
    Get-Content "$Log.tmp", "$Log.err" -ErrorAction SilentlyContinue | Out-File $Log -Append -Encoding utf8
    Remove-Item "$Log.tmp", "$Log.err" -ErrorAction SilentlyContinue
    return $p.ExitCode
}

Remove-Item "$Src.bsp", "$Src.lin", "$Src.prt" -ErrorAction SilentlyContinue
$rc = Run-Tool vbsp (Join-Path $PP "vbsp++.exe") "-threads $Threads -game `"$Prof`" `"$Src.vmf`""
if (Test-Path "$Src.lin") { Write-Host "LEAK ($Src.lin) - voir $Log"; exit 2 }
if ($rc -ne 0 -or -not (Test-Path "$Src.bsp")) { Write-Host "vbsp a echoue (code $rc) - voir $Log"; exit 1 }
$vis = if ($Mode -eq "test") { "-fast " } else { "" }
$rc = Run-Tool vvis (Join-Path $PP "vvis++.exe") "$vis-threads $Threads -game `"$Prof`" `"$Src`""
if ($rc -ne 0) { Write-Host "vvis a echoue (code $rc)"; exit 1 }
$rad = if ($Mode -eq "final") { "-ldr -final -noskyboxrecurse -StaticPropLighting -StaticPropPolys" } else { "-ldr -fast -noskyboxrecurse -StaticPropLighting" }   # -noskyboxrecurse : le relief du ciel 3D (copie 1/16 de la map) ne doit pas faire d ombre sur la map
if ($Cpu) { $rad += " -cpu" }
$rc = Run-Tool vrad (Join-Path $PP "vrad++.exe") "$rad -threads $Threads -game `"$Prof`" `"$Src`""
if ($rc -ne 0) { Write-Host "vrad a echoue (code $rc)"; exit 1 }
$rc = Run-Tool bspzip (Join-Path $PP "bspzip++.exe") "-repack -compress -threads $Threads -game `"$Prof`" `"$Src.bsp`""
if ($rc -ne 0) { Write-Host "bspzip a echoue (code $rc)"; exit 1 }

$alertes = Select-String -Path $Log -Pattern "Unable to load|missing material|Material not found" | ForEach-Object { $_.Line.Trim() } | Select-Object -Unique
if ($alertes) { Write-Host "ALERTE :"; $alertes | Select-Object -First 20 | ForEach-Object { Write-Host "  $_" } }
$t["taille_mo"] = [math]::Round((Get-Item "$Src.bsp").Length / 1MB, 1)
$t | ConvertTo-Json | Out-File (Join-Path $Logs "temps_$Name.json") -Encoding utf8
if (-not $NoCopy) { Copy-Item "$Src.bsp" (Join-Path $GmodGame "maps\$Name.bsp") -Force }
Write-Host "OK $Name.bsp $($t | ConvertTo-Json -Compress)"
exit 0
