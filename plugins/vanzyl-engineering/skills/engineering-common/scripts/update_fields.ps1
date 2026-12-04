param([Parameter(Mandatory)][string]$Doc, [string]$Pdf)
# Updates contents, lists, figure/table/equation references through Word and optionally writes a PDF for checking.
$Doc = (Resolve-Path $Doc).Path
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
    $d = $w.Documents.Open($Doc)
    [void]$d.Fields.Update()
    foreach ($x in $d.TablesOfContents) { $x.Update() }
    foreach ($x in $d.TablesOfFigures) { $x.Update() }
    [void]$d.Fields.Update()
    $bad = 0
    foreach ($f in $d.Fields) { if ($f.Result.Text -match 'Error') { $bad++; $f.Code.Text } }
    "pages $($d.ComputeStatistics(2)), bad fields $bad, contents $($d.TablesOfContents.Count), lists $($d.TablesOfFigures.Count)"
    $d.Save()
    if ($Pdf) { $d.ExportAsFixedFormat([IO.Path]::GetFullPath($Pdf), 17) }
    $d.Close(0)
} finally { $w.Quit() }
