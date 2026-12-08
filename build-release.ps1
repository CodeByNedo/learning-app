$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$appVersion = & $python -c 'from version import APP_VERSION; print(APP_VERSION)'
& $python -m unittest -q test_app test_study_improvements test_practice test_desktop_timer test_updates
if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
New-Item -ItemType Directory -Path 'build\prerequisites' -Force | Out-Null
$bootstrap = Join-Path $PSScriptRoot 'build\prerequisites\MicrosoftEdgeWebview2Setup.exe'
Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $bootstrap
$signature = Get-AuthenticodeSignature -LiteralPath $bootstrap
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { throw 'WebView2 bootstrapper signature verification failed' }
& $python installer/write_version.py
if ($LASTEXITCODE -ne 0) { throw 'Version generation failed' }
& $python -m PyInstaller --noconfirm Ajde.spec
if ($LASTEXITCODE -ne 0) { throw 'Application build failed' }
$compiler = Get-ChildItem -LiteralPath "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (!$compiler) { throw 'Install Inno Setup 6, then rerun this script.' }
& $compiler.FullName "/DAppVersion=$appVersion" 'installer\Ajde.iss'
if ($LASTEXITCODE -ne 0) { throw 'Installer build failed' }
$setup = Join-Path $PSScriptRoot "release\Ajde-Setup-$appVersion.exe"
$zip = Join-Path $PSScriptRoot "release\Ajde-$appVersion-Windows.zip"
Compress-Archive -LiteralPath $setup -DestinationPath $zip -Force
$hashes = @($setup, $zip) | ForEach-Object { $hash = Get-FileHash -LiteralPath $_ -Algorithm SHA256; "$($hash.Hash.ToLower())  $([IO.Path]::GetFileName($_))" }
$hashes | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'release\SHA256SUMS.txt') -Encoding utf8
Write-Output "Ready: $zip"
