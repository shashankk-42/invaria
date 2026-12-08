$out = Join-Path (Get-Location) 'report-output/edi'
$path = (Get-Item (Join-Path $out 'Invaria_EDI_Project_Report_Submission.docx')).FullName
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($path,$false,$false)
    try {
      $doc.Repaginate()
      [void]$doc.Fields.Update()
      $doc.Repaginate()
      [void]$doc.Fields.Update()
      $doc.Repaginate()
      $doc.Save()
      $doc.ExportAsFixedFormat((Join-Path $out 'Invaria_EDI_Project_Report_Submission.pdf'),17)
      'Word page count: '+$doc.ComputeStatistics(2)
    } finally { $doc.Close(0) }
} finally { $word.Quit(0) }
