$ErrorActionPreference = 'Stop'
$config = Join-Path $PSScriptRoot 'runtime-windows.txt'
if (!(Test-Path -LiteralPath $config)) {
    throw 'Windows runtime missing. Run install-windows.ps1 first.'
}
$runtime = (Get-Content -LiteralPath $config -Raw).Trim()
$poppler = (Get-Content -LiteralPath (Join-Path $runtime 'poppler-bin.txt') -Raw).Trim()
$oldPath = $env:Path
$oldFonts = $env:TYPST_FONT_PATHS
try {
    $env:Path = "$runtime\bin;$runtime\node;$runtime\npm;$poppler;$oldPath"
    $env:TYPST_FONT_PATHS = Join-Path $runtime 'fonts'
    & (Join-Path $runtime 'python\python.exe') -E -s -B (Join-Path $PSScriptRoot 'kordoc.py') @args
    exit $LASTEXITCODE
} finally {
    $env:Path = $oldPath
    $env:TYPST_FONT_PATHS = $oldFonts
}
