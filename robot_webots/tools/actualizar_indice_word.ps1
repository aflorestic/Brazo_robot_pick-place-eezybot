param([string]$docx, [string]$pdf)
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
    $d = $w.Documents.Open($docx, $false, $false)
    $d.Fields.Update() | Out-Null
    foreach ($t in $d.TablesOfContents) { $t.Update() }
    $d.Repaginate()
    $d.Fields.Update() | Out-Null
    "paginas: " + $d.ComputeStatistics(2)
    $d.Save()
    $d.ExportAsFixedFormat($pdf, 17)
    $d.Close($false)
    "ok"
} finally {
    $w.Quit()
}
