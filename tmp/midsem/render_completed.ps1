$ErrorActionPreference = 'Stop'
$output = Join-Path (Get-Location) 'artifacts/FF_180_Midsem_Review_2_Completed.docx'
$pdf = Join-Path (Get-Location) 'artifacts/FF_180_Midsem_Review_2_Completed.pdf'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open((Get-Item $output).FullName, $false, $true)
    try {
        $doc.Repaginate()
        $doc.ExportAsFixedFormat($pdf, 17)
        'Word page count: ' + $doc.ComputeStatistics(2)
    } finally { $doc.Close(0) }
} finally { $word.Quit(0) }
