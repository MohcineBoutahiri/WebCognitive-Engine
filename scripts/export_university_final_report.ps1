# Mise à jour native des champs et export PDF. Ne touche qu'au nouveau rapport.
$ErrorActionPreference = 'Stop'
$reportRoot = Split-Path -Parent $PSScriptRoot
$reportDocx = Join-Path $reportRoot 'docs\rapport-WebCognitive.docx'
$reportPdf = Join-Path $reportRoot 'docs\rapport-WebCognitive.pdf'
$reportEvidence = Join-Path $reportRoot 'reports\final_report_20261128\word_layout.json'
$reportWord = $null
$reportDocument = $null
try {
    $reportWord = New-Object -ComObject Word.Application
    $reportWord.Visible = $false
    $reportWord.DisplayAlerts = 0
    $reportDocument = $reportWord.Documents.Open($reportDocx, $false, $false)
    # Trois passes permettent la stabilisation de la pagination des listes.
    for ($reportPass = 0; $reportPass -lt 3; $reportPass++) {
        $reportDocument.Fields.Update() | Out-Null
        for ($reportIndex=1; $reportIndex -le $reportDocument.TablesOfContents.Count; $reportIndex++) { $reportDocument.TablesOfContents.Item($reportIndex).Update() }
        for ($reportIndex=1; $reportIndex -le $reportDocument.TablesOfFigures.Count; $reportIndex++) { $reportDocument.TablesOfFigures.Item($reportIndex).Update() }
        $reportDocument.Repaginate()
    }
    Write-Output 'Champs et pagination actualises.'
    $reportManifest = Get-Content (Join-Path $reportRoot 'reports\final_report_20261128\content_manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $reportHeadings = $reportManifest.headings
    # Le controle PDF determine ensuite le debut physique du corps.
    $reportBodyPage = 0
    $reportLists = @(
        @{Code='TOC';Result=$reportDocument.TablesOfContents.Item(1).Range.Text},
        @{Code='Figures';Result=$reportDocument.TablesOfFigures.Item(1).Range.Text},
        @{Code='Tables';Result=$reportDocument.TablesOfFigures.Item(2).Range.Text}
    )
    $reportDocument.Save()
    $reportDocument.ExportAsFixedFormat($reportPdf,17,$false,0,0,1,999,0,$true,$true,1,$true,$true,$false)
    [pscustomobject]@{Pages=$reportDocument.ComputeStatistics(2);BodyStartPage=$reportBodyPage;WordVersion=$reportWord.Version;Headings=$reportHeadings;Lists=$reportLists} |
        ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $reportEvidence -Encoding UTF8
    Write-Output ('PDF exporté : ' + $reportPdf)
    Write-Output ('Pages : ' + $reportDocument.ComputeStatistics(2))
} finally {
    if ($null -ne $reportDocument) { $reportDocument.Close($false) }
    if ($null -ne $reportWord) { $reportWord.Quit() }
}
