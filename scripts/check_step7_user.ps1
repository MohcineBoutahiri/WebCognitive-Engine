param([string]$ApiUrl = 'http://127.0.0.1:8000')
# À exécuter dans le terminal de l'utilisateur. Ce script ne change aucune ACL.
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory
$step7Python = (Resolve-Path '..\WebCognitive\.venv\Scripts\python.exe').Path
$checkDirectory = Join-Path $projectDirectory 'reports\step7\final_correction\user_check'
New-Item -ItemType Directory -Path $checkDirectory -Force | Out-Null
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [System.Security.Principal.WindowsPrincipal]::new($identity)
[pscustomobject]@{Identity=$identity.Name;Sid=$identity.User.Value;AdminToken=$principal.IsInRole([System.Security.Principal.WindowsBuiltInRole]::Administrator)} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $checkDirectory 'identity.json') -Encoding UTF8
$targets = @('data\vectorized')
foreach ($configuration in 'size_300_overlap_60','size_500_overlap_100','size_800_overlap_160') {
    $targets += "data\vectorized\$configuration"
    $targets += "data\vectorized\$configuration\manifest.json"
    $targets += "data\vectorized\$configuration\chunks.jsonl"
}
$evidence = foreach ($target in $targets) {
    try {
        $acl = Get-Acl -LiteralPath $target -ErrorAction Stop
        [pscustomobject]@{Path=$target;Owner=$acl.Owner;Protected=$acl.AreAccessRulesProtected;Sddl=$acl.Sddl;Error=$null}
    } catch {
        [pscustomobject]@{Path=$target;Error=$_.Exception.Message}
    }
}
$evidence | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $checkDirectory 'acl.json') -Encoding UTF8
& $step7Python scripts/diagnose_step7_access.py --output (Join-Path $checkDirectory 'read_diagnostic.json')
$readExitCode = $LASTEXITCODE
try {
    $analytics = Invoke-RestMethod ($ApiUrl.TrimEnd('/') + '/analytics') -TimeoutSec 30
    $analytics | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $checkDirectory 'analytics_http.json') -Encoding UTF8
    Write-Host 'GET /analytics : OK'
    $analytics.summary | Format-List
} catch {
    Write-Warning ('GET /analytics : ' + $_.Exception.Message)
}
Write-Host ('Compte effectivement testé : ' + $identity.Name)
Write-Host ('Diagnostic de lecture : code ' + $readExitCode + ' (0 = trois configurations accessibles ; 2 = au moins une indisponible).')
Write-Host ('Preuves : ' + $checkDirectory)
