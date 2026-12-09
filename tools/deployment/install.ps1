param(
    [Parameter(Mandatory=$true)][string]$Instance,
    [string]$Python = "python"
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$store = Join-Path $env:LOCALAPPDATA 'Mynx Workbench'
$profilePath = [IO.Path]::GetFullPath($Instance)
$profiles = Join-Path $env:APPDATA 'ModrinthApp\profiles'
if ([IO.Path]::GetDirectoryName($profilePath) -ne $profiles -or
    [IO.Path]::GetFileName($profilePath) -match 'Workbench|26\.1\.2') {
    throw 'Supply the exact authorized Modrinth 26.2 gameplay instance.'
}
New-Item -ItemType Directory -Force -Path $store | Out-Null
$version = & $Python -c "import sys; print(f'{sys.version_info.major}{sys.version_info.minor}')"
if ($LASTEXITCODE) { throw 'A standalone Python 3.12 or later is required.' }
$runtime = Join-Path $store ("runtime-py" + $version)
if (!(Test-Path -LiteralPath "$runtime\Scripts\python.exe")) {
    & $Python -m venv $runtime
    if ($LASTEXITCODE) { throw 'Python environment setup failed.' }
}
& "$runtime\Scripts\python.exe" -m pip install -r (Join-Path $PSScriptRoot requirements.txt)
if ($LASTEXITCODE) { throw 'Desktop dependency installation failed.' }
& git -C $repo fetch --no-tags origin 'refs/heads/main:refs/remotes/origin/main'
if ($LASTEXITCODE) { throw 'Unable to refresh the installer from main.' }
$revision = & git -C $repo rev-parse origin/main
if ($LASTEXITCODE -or $revision -notmatch '^[0-9a-f]{40}$') { throw 'Invalid main revision.' }
$app = Join-Path $store ("app\" + $revision)
if (!(Test-Path -LiteralPath "$app\tools\mynx_desktop.pyw")) {
    $stage = Join-Path $store ([Guid]::NewGuid().ToString())
    $bundle = $stage + '.zip'
    & git -C $repo archive --format=zip "--output=$bundle" $revision -- tools/deployment tools/mynx_desktop.pyw tools/workbench_dashboard.py tools/workbench.py tools/artifact_retention.py tools/__init__.py third_party/bootstrap-icons/bootstrap-icons.svg
    if ($LASTEXITCODE) { throw 'Desktop components are unavailable on main.' }
    Expand-Archive -LiteralPath $bundle -DestinationPath $stage
    New-Item -ItemType Directory -Force -Path (Split-Path $app) | Out-Null
    Move-Item -LiteralPath $stage -Destination $app
    Remove-Item -LiteralPath $bundle
}
@{instance=$profilePath; repository=$repo} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $store config.json) -Encoding utf8
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Mynx Workbench.lnk'))
$link.TargetPath = "$runtime\Scripts\pythonw.exe"
$link.Arguments = '"' + (Join-Path $app 'tools\mynx_desktop.pyw') + '"'
$link.WorkingDirectory = $repo
$link.Description = 'Open Mynx Workbench'
$link.Save()
Write-Output $link.FullName
