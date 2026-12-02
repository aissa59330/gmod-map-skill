# Installe l'Atelier comme application de bureau (Electron) et crée le raccourci « Atelier » sur le bureau.
# Usage : double-clic sur installer.bat (ou, dans PowerShell : .\installer.ps1). Rien n'est installé en dehors
# du dossier app\node_modules, à part le raccourci sur le bureau.
param([string]$Bureau = [Environment]::GetFolderPath("Desktop"))   # -Bureau : autre dossier (tests)
$ErrorActionPreference = "Stop"
$ici = $PSScriptRoot
$app = Join-Path $ici "app"

function Stop-Erreur($msg) { Write-Host "`n  $msg`n" -ForegroundColor Red; Read-Host "Appuie sur Entrée pour fermer"; exit 1 }

# 1. Python + srctools (le serveur de l'Atelier)
$py = $null
foreach ($c in @("python", "py")) { if (Get-Command $c -ErrorAction SilentlyContinue) { $py = $c; break } }
if (-not $py) { Stop-Erreur "Python est introuvable. Installe Python 3.10+ (python.org) en cochant « Add Python to PATH », puis relance." }
& $py -c "import srctools" 2>$null
if ($LASTEXITCODE -ne 0) { Stop-Erreur "Il manque srctools. Tape dans PowerShell :  $py -m pip install srctools   puis relance." }
Write-Host "Python et srctools : OK"

# 2. Node.js (npm) pour télécharger Electron
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Stop-Erreur "Node.js est introuvable. Installe la version LTS depuis nodejs.org, puis relance."
}
Write-Host "Node.js : OK"

# 3. Electron dans app\node_modules
$electron = Join-Path $app "node_modules\electron\dist\electron.exe"
if (-not (Test-Path $electron)) {
    Write-Host "Téléchargement d'Electron (une seule fois, ~100 Mo)..."
    Push-Location $app
    try {
        npm install --no-audit --no-fund
        # les npm récents peuvent bloquer le script qui télécharge electron.exe : on le lance nous-mêmes
        if (-not (Test-Path $electron)) { node "node_modules\electron\install.js" }
    } finally { Pop-Location }
    if (-not (Test-Path $electron)) { Stop-Erreur "L'installation d'Electron a échoué (voir les messages ci-dessus)." }
}
Write-Host "Electron : OK"

# 4. Raccourci sur le bureau (le vrai bureau, même s'il est dans OneDrive)
$lnk = Join-Path $Bureau "Atelier.lnk"
$sh = New-Object -ComObject WScript.Shell
$r = $sh.CreateShortcut($lnk)
$r.TargetPath = $electron
$r.Arguments = "`"$app`""
$r.WorkingDirectory = $app
$r.IconLocation = (Join-Path $app "icone.ico")
$r.Description = "Atelier - éditeur de maps Gmod"
$r.Save()
Write-Host "`nRaccourci créé : $lnk" -ForegroundColor Green
Write-Host "Double-clic sur « Atelier » sur ton bureau pour l'ouvrir."
