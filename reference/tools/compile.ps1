# Compile givre_noir : vbsp -> vvis -> vrad -> copie du .bsp dans garrysmod\maps
# Usage : tools\compile.ps1 [-Tools pp|stock] [-Mode test|final] [-Cpu] [-Threads 16] [-Tag iter_1]
#   pp (défaut) = VVIS++ / VRAD++ / BSPZIP++ de ficool2 (dossier $PP) ; stock = exe de Gmod (comparaison, dépannage)
#   test = vvis/vrad -fast (visibilité dégradée, JAMAIS livré) ; final = vvis complet + vrad -final
#   -Cpu : VRAD++ sans GPU (livraison d'une map avec herbe / detail props : ils sortent noirs en GPU)
param(
    [ValidateSet("pp", "stock")][string]$Tools = "pp",
    [ValidateSet("test", "final")][string]$Mode = "final",
    [switch]$Cpu,
    [int]$Threads = 16,
    [string]$Tag = "latest",
    [string]$GMod = "C:\Program Files (x86)\Steam\steamapps\common\GarrysMod",
    [string]$PP = "C:\Maps\tools_pp\tools++_windows"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Bin = Join-Path $GMod "bin\win64"
if (-not (Test-Path (Join-Path $Bin "vbsp.exe"))) { $Bin = Join-Path $GMod "bin" }
$exe = @{ vbsp = (Join-Path $Bin "vbsp.exe"); vvis = (Join-Path $Bin "vvis.exe"); vrad = (Join-Path $Bin "vrad.exe"); bspzip = (Join-Path $Bin "bspzip.exe") }
if ($Tools -eq "pp") {
    foreach ($k in "vvis", "vrad", "bspzip") { $exe[$k] = Join-Path $PP "$k++.exe" }
    foreach ($k in "vvis", "vrad", "bspzip") { if (-not (Test-Path $exe[$k])) { Write-Host "Outil ++ introuvable : $($exe[$k]) (demander avant de le telecharger)"; exit 6 } }
}
$times = [ordered]@{}
$Game = Join-Path $GMod "garrysmod"
$GmodGame = $Game       # destination du .bsp (garrysmod\maps), indépendante du profil de compilation
# Profil de compilation (dans le projet, rien n'est modifié dans Garry's Mod) :
# copie de gameinfo.txt + cfg/mount.cfg qui monte garrysmod et les addons Workshop extraits
# listés dans tools/content_paths.txt (le vbsp de Gmod ignore les chemins absolus de gameinfo.txt).
$Paths = Join-Path $PSScriptRoot "content_paths.txt"
if (Test-Path $Paths) {
    $Prof = Join-Path $Root "compile_game"
    New-Item -ItemType Directory -Force (Join-Path $Prof "cfg") | Out-Null
    Copy-Item (Join-Path $GmodGame "gameinfo.txt") $Prof -Force
    foreach ($rad in (Join-Path $GmodGame "lights.rad"), (Join-Path $GMod "bin\lights.rad")) {
        if (Test-Path $rad) { Copy-Item $rad $Prof -Force; break }
    }
    $mounts = @("`t`"garrysmod`"`t`"$GmodGame`"")
    foreach ($line in Get-Content $Paths) {
        if (-not $line -or $line.StartsWith("#")) { continue }
        if (-not (Test-Path $line)) { Write-Host "Contenu introuvable : $line"; exit 4 }
        $mounts += "`t`"$(Split-Path $line -Leaf)`"`t`"$line`""
    }
    "`"mountcfg`"`r`n{`r`n$($mounts -join "`r`n")`r`n}" | Out-File (Join-Path $Prof "cfg\mount.cfg") -Encoding ascii
    $Game = $Prof
}
$Src = Join-Path $Root "maps_src\givre_noir"
$Logs = Join-Path $Root "logs"
New-Item -ItemType Directory -Force $Logs | Out-Null
$Log = Join-Path $Logs "compile_$Tag.log"
"=== compile $Tag  $(Get-Date -Format s)  tools=$Tools mode=$Mode cpu=$Cpu threads=$Threads" | Out-File $Log -Encoding utf8

function Run-Tool($key, $toolArgs) {
    "`n>>> $($exe[$key]) $toolArgs" | Out-File $Log -Append -Encoding utf8
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $exe[$key] -ArgumentList $toolArgs -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput "$Log.tmp" -RedirectStandardError "$Log.err"
    $sw.Stop(); $script:times[$key] = [math]::Round($sw.Elapsed.TotalSeconds, 1)
    Get-Content "$Log.tmp", "$Log.err" -ErrorAction SilentlyContinue | Out-File $Log -Append -Encoding utf8
    Remove-Item "$Log.tmp", "$Log.err" -ErrorAction SilentlyContinue
    return $p.ExitCode
}

Remove-Item "$Src.bsp", "$Src.lin", "$Src.prt" -ErrorAction SilentlyContinue
$visFast = if ($Mode -eq "test") { "-fast " } else { "" }      # VVIS complet en final (sinon tout est rendu à travers les murs)
$rc = Run-Tool "vbsp" "-threads $Threads -game `"$Game`" `"$Src.vmf`""
if (Test-Path "$Src.lin") { Write-Host "LEAK detecte ($Src.lin) - voir $Log"; exit 2 }
if ($rc -ne 0 -or -not (Test-Path "$Src.bsp")) { Write-Host "vbsp a echoue (code $rc) - voir $Log"; exit 1 }
$rc = Run-Tool "vvis" "$visFast-threads $Threads -game `"$Game`" `"$Src`""
if ($rc -ne 0) { Write-Host "vvis a echoue (code $rc)"; exit 1 }
$radArgs = if ($Mode -eq "final") { "-ldr -final -noskyboxrecurse -StaticPropLighting -StaticPropPolys" } else { "-fast -ldr -noskyboxrecurse -StaticPropLighting" }   # -noskyboxrecurse : un ciel 3D qui recopie le relief fait des taches noires
if ($Cpu -and $Tools -eq "pp") { $radArgs += " -cpu" }
$rc = Run-Tool "vrad" "$radArgs -threads $Threads -game `"$Game`" `"$Src`""
if ($rc -ne 0) { Write-Host "vrad a echoue (code $rc)"; exit 1 }
# fichiers que les outils n'ont pas pu lire (ex. chemin > 260 caractères) : à corriger, sinon props mal éclairés
$unread = Select-String -Path $Log -Pattern "Unable to load file" | ForEach-Object { $_.Line.Trim() } | Select-Object -Unique
if ($unread) { Write-Host "ALERTE fichiers illisibles :"; $unread | ForEach-Object { Write-Host "  $_" } }
# textures maison (panneaux) embarquées dans le .bsp : aucun addon nécessaire
$Pack = Join-Path $Root "compile_game\pack_list.txt"
# liste reconstruite ICI à chaque compilation, depuis tous les dossiers de contenu maison :
# un script de textures ou de sons ne peut plus l'écraser avec une liste partielle
$CG = Join-Path $Root "compile_game"
$lines = @()
foreach ($sub in "materials\givre_noir", "sound\givre_noir", "models\givre_noir", "models\gnl") {
    $d = Join-Path $CG $sub
    if (Test-Path $d) {
        Get-ChildItem $d -Recurse -File | ForEach-Object {
            $lines += $_.FullName.Substring($CG.Length + 1).Replace("\", "/")
            $lines += $_.FullName
        }
    }
}
# contenu pris aux packs Workshop NON requis (4 packs requis max) : embarqué aussi (tools/embed_content.py)
& python (Join-Path $PSScriptRoot "embed_content.py") | Out-File $Log -Append -Encoding utf8
$Emb = "C:\Users\<UTILISATEUR>\gn_content\_embed"     # chemin court (limite des 260 caractères de bspzip)
$nEmb = 0
if (Test-Path $Emb) {
    Get-ChildItem $Emb -Recurse -File | ForEach-Object {
        $lines += $_.FullName.Substring($Emb.Length + 1).Replace("\", "/")
        $lines += $_.FullName
        $nEmb++
    }
}
$lines | Out-File $Pack -Encoding ascii
"pack : $($lines.Count / 2) fichiers maison" | Out-File $Log -Append -Encoding utf8
if (Test-Path $Pack) {
    $rc = Run-Tool "bspzip" "-game `"$Game`" -addlist `"$Src.bsp`" `"$Pack`" `"$Src.packed.bsp`""
    if ($rc -ne 0 -or -not (Test-Path "$Src.packed.bsp")) { Write-Host "bspzip a echoue (code $rc)"; exit 1 }
    Move-Item "$Src.packed.bsp" "$Src.bsp" -Force
    # contrôle : tout le contenu maison doit être DANS le .bsp (sinon textures violettes / modèles ERROR en jeu)
    $inBsp = (& $exe.bspzip -dir "$Src.bsp" | Select-String -Pattern "^(materials/givre_noir|sound/givre_noir|models/givre_noir|models/gnl)/").Count
    $expected = $lines.Count / 2 - $nEmb
    "pack verifie : $inBsp / $expected" | Out-File $Log -Append -Encoding utf8
    if ($inBsp -lt $expected) { Write-Host "ALERTE contenu maison incomplet dans le .bsp : $inBsp / $expected"; exit 5 }
}
# compression LZMA (BSPZIP++ seulement : le bspzip de Gmod ne compresse pas)
if ($Tools -eq "pp") {
    $rc = Run-Tool "bspzip" "-repack -compress -threads $Threads -game `"$Game`" `"$Src.bsp`""
    if ($rc -ne 0) { Write-Host "bspzip++ -repack a echoue (code $rc)"; exit 1 }
}
$times["taille_mo"] = [math]::Round((Get-Item "$Src.bsp").Length / 1MB, 1)
$times | ConvertTo-Json | Out-File (Join-Path $Logs "times_$Tag.json") -Encoding utf8
Copy-Item "$Src.bsp" (Join-Path $GmodGame "maps\givre_noir.bsp") -Force
$size = [math]::Round((Get-Item "$Src.bsp").Length / 1MB, 1)
Write-Host "OK : givre_noir.bsp ($size Mo) copie dans garrysmod\maps. Log : $Log"
exit 0
