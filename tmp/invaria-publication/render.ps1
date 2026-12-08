param([string]$SourceDirectory, [string]$OutputDirectory, [string[]]$Names)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  foreach ($name in $Names) {
    $doc = $word.Documents.Open((Join-Path $SourceDirectory $name), $false, $true)
    try {
      $doc.Repaginate()
      $pdf = Join-Path $OutputDirectory ([IO.Path]::GetFileNameWithoutExtension($name) + '.pdf')
      $doc.ExportAsFixedFormat($pdf,17)
      Write-Output "$name $($doc.ComputeStatistics(2))"
    } finally { $doc.Close(0) }
  }
} finally { $word.Quit(0) }
