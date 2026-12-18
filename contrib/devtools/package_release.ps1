# Copyright (c) 2026 The Newcoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
# Build a Windows release zip from build\bin\Release.
param([string]$Version = "1.0.0")
$ErrorActionPreference = "Stop"
$root = Resolve-Path "$PSScriptRoot\..\.."
$stage = Join-Path $root "build\release\newcoin-$Version"
Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $stage | Out-Null
foreach ($exe in "newcoin-qt", "newcoind", "newcoin-cli", "newcoin-wallet") {
    Copy-Item (Join-Path $root "build\bin\Release\$exe.exe") $stage
}
Copy-Item (Join-Path $root "README.md"), (Join-Path $root "COPYING") $stage
$zip = Join-Path $root "build\release\newcoin-$Version-win64.zip"
Remove-Item -Force $zip -ErrorAction SilentlyContinue
Compress-Archive -Path $stage -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip | ForEach-Object { "$($_.Hash.ToLower())  newcoin-$Version-win64.zip" } | Set-Content "$zip.sha256"
Write-Output $zip
