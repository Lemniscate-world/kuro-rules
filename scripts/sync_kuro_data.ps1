<#
.SYNOPSIS
    Sync kuro-data: pousse les fichiers de pilotage locaux (gitignores)
    vers le serveur Kuro via SSH/SCP (transport chiffre + chmod 600).
.DESCRIPTION
    Fichiers synchronises :
      - pipeline.local.json  (suivi interviews)
      - finances.local.json  (depenses/recettes)
      - strategy.local.json  (objectifs, focus trimestre, concurrents)
      - TRUTH_DAILY.md       (verite du jour)
      - kuro_brief.md        (brief co-fondateur R136 genere localement, lu par le bot WhatsApp en DM)
    Destinations : /home/gad/kuro-data/ (mode 600, dossier 700)
    Non versionnes localement (gitignores) et non versionnes distants.
#>
param(
    [string]$Server = 'gad@192.168.1.84',
    [string]$LocalDir = 'C:\Users\Utilisateur\Documents\kuro-rules',
    [string]$RemoteDir = '/home/gad/kuro-data',
    [int]$TimeoutSec = 25
)

$ErrorActionPreference = 'Stop'
$files = @(
    @{ Local = 'pipeline.local.json'; Remote = 'pipeline.local.json' },
    @{ Local = 'finances.local.json'; Remote = 'finances.local.json' },
    @{ Local = 'strategy.local.json'; Remote = 'strategy.local.json' },
    @{ Local = 'TRUTH_DAILY.md'; Remote = 'TRUTH_DAILY.md' },
    @{ Local = 'kuro_brief.local.md'; Remote = 'kuro_brief.md' }
)
$sshOpts = @('-o', "ConnectTimeout=$TimeoutSec", '-o', 'BatchMode=yes')
$MaxAttempts = 3   # R116 : SSH ephemere (timeout 07:00) ne doit plus tuer la synchro

# R136 : brief co-fondateur frais (projet courant + projets actifs + alertes).
# --out : ecriture UTF-8 directe par Python (evite le double encodage PowerShell).
$briefScript = Join-Path $LocalDir 'scripts\kuro_brief.py'
$briefOut = Join-Path $LocalDir 'kuro_brief.local.md'
if (Test-Path $briefScript) {
    try {
        & python $briefScript --cwd $LocalDir --out $briefOut 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $briefOut) -or (Get-Item $briefOut).Length -eq 0) {
            Write-Warning 'kuro_brief: generation vide, brief precedent conserve'
        }
    } catch { Write-Warning "kuro_brief: echec generation ($_)" }
} else { Write-Warning 'kuro_brief.py absent : brief non regenere' }

$ok = 0; $skip = 0; $fail = 0
foreach ($f in $files) {
    $src = Join-Path $LocalDir $f.Local
    if (-not (Test-Path $src)) { Write-Warning "absent: $($f.Local)"; $skip++; continue }
    $sent = $false
    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        scp @sshOpts $src "${Server}:${RemoteDir}/$($f.Remote)"
        if ($LASTEXITCODE -eq 0) { $sent = $true; break }
        Write-Warning "scp KO: $($f.Local) (tentative $attempt/$MaxAttempts)"
        if ($attempt -lt $MaxAttempts) { Start-Sleep -Seconds 5 }
    }
    if ($sent) { $ok++; Write-Host "ok: $($f.Remote)" }
    else { $fail++; Write-Warning "scp abandonne apres $MaxAttempts essais: $($f.Local)" }
}

# Verrouillage des permissions cote serveur (defense en profondeur) —
# non bloquant : si le serveur est down, la synchro partielle reste valable.
if ($ok -gt 0) {
    $remote = "chmod 600 $RemoteDir/* 2>/dev/null; ls -la $RemoteDir"
    ssh @sshOpts $Server $remote | Out-Host
}

Write-Host "SYNC-DONE ok=$ok skip=$skip fail=$fail"
exit $(if ($fail -eq 0 -and $ok -gt 0) { 0 } else { 1 })
