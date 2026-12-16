param(
    [switch] $Replace,
    [string] $UserRoot = [Environment]::GetFolderPath('UserProfile')
)
$ErrorActionPreference = 'Stop'
if ([Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
    throw 'This installer supports Windows x64.'
}
$source = Split-Path -Parent $PSScriptRoot
$skills = Join-Path $UserRoot '.agents\skills'
$state = Join-Path $UserRoot '.local\share\kordoc-typst'
$destination = Join-Path $skills 'kordoc-typst'
if ((Test-Path -LiteralPath $destination) -and !$Replace) {
    throw 'KORDOC-Typst already exists. Rerun with -Replace to retain a backup.'
}
New-Item -ItemType Directory -Force -Path $skills, $state | Out-Null
$id = [Guid]::NewGuid().ToString('N')
$runtime = Join-Path $state "runtime.$id"
$candidate = Join-Path $state "candidate.$id"
$backup = Join-Path $state "backup.$id"
$installed = $false

function Download-Checked($Url, $Path, $Sha256) {
    Write-Output "Downloading $([IO.Path]::GetFileName(([Uri]$Url).AbsolutePath))"
    & "$env:SystemRoot\System32\curl.exe" --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --connect-timeout 15 --max-time 120 --output $Path $Url
    Require-Success 'curl'
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Sha256) {
        throw "Checksum mismatch for $Url"
    }
}

function Expand-Checked($Url, $Directory, $Sha256) {
    $archive = Join-Path $runtime "$Directory.zip"
    Download-Checked $Url $archive $Sha256
    Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $runtime $Directory)
    Remove-Item -LiteralPath $archive
}

function Require-Success($Tool) {
    if ($LASTEXITCODE -ne 0) { throw "$Tool exited with code $LASTEXITCODE" }
}

$previousPath = $env:Path
$previousCache = $env:npm_config_cache
try {
    New-Item -ItemType Directory -Path $runtime, $candidate | Out-Null
    New-Item -ItemType Directory -Path "$runtime\bin", "$runtime\fonts" | Out-Null
    Expand-Checked 'https://api.nuget.org/v3-flatcontainer/python/3.13.11/python.3.13.11.nupkg' 'python-package' '56060654f7a552992cf27f64ac427001446f2c3f15b6acb41b1b8f38a75b5403'
    Move-Item -LiteralPath "$runtime\python-package\tools" -Destination "$runtime\python"
    Remove-Item -LiteralPath "$runtime\python-package" -Recurse
    Expand-Checked 'https://nodejs.org/dist/v22.22.0/node-v22.22.0-win-x64.zip' 'node-package' 'c97fa376d2becdc8863fcd3ca2dd9a83a9f3468ee7ccf7a6d076ec66a645c77a'
    Move-Item -LiteralPath "$runtime\node-package\node-v22.22.0-win-x64" -Destination "$runtime\node"
    Remove-Item -LiteralPath "$runtime\node-package" -Recurse
    Expand-Checked 'https://github.com/typst/typst/releases/download/v0.14.2/typst-x86_64-pc-windows-msvc.zip' 'typst-package' '51353994ac83218c3497052e89b2c432c53b9d4439cdc1b361e2ea4798ebfc13'
    Move-Item -LiteralPath "$runtime\typst-package\typst-x86_64-pc-windows-msvc\typst.exe" -Destination "$runtime\bin"
    Remove-Item -LiteralPath "$runtime\typst-package" -Recurse
    Expand-Checked 'https://github.com/oschwartz10612/poppler-windows/releases/download/v26.09.0-0/Release-26.09.0-0.zip' 'poppler' '7a6f256a0ddf7536182246a5733331bf4677cbcc34f4663774947ad34556c8d0'
    $poppler = @(Get-ChildItem -LiteralPath "$runtime\poppler" -Filter 'pdftotext.exe' -File -Recurse)
    if ($poppler.Count -ne 1) { throw 'Expected one pdftotext.exe in the Poppler archive.' }
    Set-Content -LiteralPath "$runtime\poppler-bin.txt" -Encoding UTF8 -Value $poppler[0].DirectoryName
    $fonts = 'https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004/Sans/OTF/Korean'
    Download-Checked "$fonts/NotoSansCJKkr-Regular.otf" "$runtime\fonts\NotoSansCJKkr-Regular.otf" '6bcb2a0703aa137e874fc2dffa85f6c21ba9a67fa329e81b8c801663af7e992a'
    Download-Checked "$fonts/NotoSansCJKkr-Bold.otf" "$runtime\fonts\NotoSansCJKkr-Bold.otf" '26d0c6748500a0444844280b308f5b62c7ae92ac6c6ac88148e502dd211eb52a'

    & "$runtime\python\python.exe" -I -m pip --isolated --disable-pip-version-check install --no-cache-dir --index-url https://pypi.org/simple --only-binary=:all: 'PyMuPDF==1.26.7'
    Require-Success 'pip'
    $env:Path = "$runtime\node;$previousPath"
    $env:npm_config_cache = "$runtime\npm-cache"
    & "$runtime\node\node.exe" "$runtime\node\node_modules\npm\bin\npm-cli.js" install --global --prefix "$runtime\npm" --registry https://registry.npmjs.org --ignore-scripts --no-audit --no-fund 'kordoc@4.25.37'
    Require-Success 'npm'
    foreach ($entry in 'SKILL.md', 'README.md', 'CHANGELOG.md', 'LICENSE', 'agents', 'assets', 'references', 'scripts', 'tests') {
        Copy-Item -LiteralPath (Join-Path $source $entry) -Destination $candidate -Recurse
    }
    Set-Content -LiteralPath "$candidate\scripts\runtime-windows.txt" -Encoding UTF8 -Value $runtime
    $doctor = & "$candidate\scripts\run-local.ps1" doctor | ConvertFrom-Json
    Require-Success 'doctor'
    foreach ($tool in 'typst', 'node', 'kordoc', 'korean_font', 'pdf_quality', 'pdftotext') {
        if (!$doctor.$tool) { throw "Unavailable after setup: $tool" }
    }
    if ($doctor.kordoc_compatibility -and $doctor.kordoc_compatibility.status -ne 'PASS') {
        throw 'KORDOC version check failed after setup.'
    }
    if (Test-Path -LiteralPath $destination) {
        if (!$Replace) { throw 'Installation directory already exists.' }
        [IO.Directory]::Move($destination, $backup)
    }
    [IO.Directory]::Move($candidate, $destination)
    $installed = $true
    Write-Output "Installed $destination"
    if (Test-Path -LiteralPath $backup) { Write-Output "Previous installation: $backup" }
} finally {
    $env:Path = $previousPath
    $env:npm_config_cache = $previousCache
    if (!$installed) {
        if ((Test-Path -LiteralPath $backup) -and !(Test-Path -LiteralPath $destination)) {
            [IO.Directory]::Move($backup, $destination)
        }
        foreach ($path in $candidate, $runtime) {
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force }
        }
    }
}
