@echo off
setlocal DisableDelayedExpansion
set "FA_SELF=%~f0"
set "FISHINGAUTO_KEY_FILE=%~dp0key.txt"
set "FA_ROLE=admin"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; try { $s=[IO.File]::ReadAllText($env:FA_SELF); $m='#'+'__FA_PS__'; $i=$s.IndexOf($m); if($i -lt 0){throw 'Invalid launcher'}; & ([scriptblock]::Create($s.Substring($i+$m.Length))) } catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%
#__FA_PS__
$ErrorActionPreference='Stop'
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
if (-not (Test-Path -LiteralPath $env:FISHINGAUTO_KEY_FILE)) { [IO.File]::WriteAllText($env:FISHINGAUTO_KEY_FILE,''); throw 'Enter your key in key.txt and reopen this launcher.' }
if ([string]::IsNullOrWhiteSpace([IO.File]::ReadAllText($env:FISHINGAUTO_KEY_FILE))) { throw 'Enter your key in key.txt and reopen this launcher.' }
$repo='Mxxchxi/FishingAuto'
$role=$env:FA_ROLE
$asset=if($role -eq 'admin'){'FishingAuto-Admin.zip'}else{'FishingAuto.zip'}
$root=Join-Path $env:LOCALAPPDATA ('FishingAutoLicensed\'+$role)
New-Item -ItemType Directory -Force -Path $root | Out-Null
$lock=[IO.File]::Open((Join-Path $root 'launcher.lock'),'OpenOrCreate','ReadWrite','None')
try {
    Write-Host '[CHECK] GitHub licensed releases'
    $releases=Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases?per_page=100" -Headers @{'User-Agent'='FishingAuto-Launcher';'Accept'='application/vnd.github+json'} -TimeoutSec 30
    $release=@($releases | Where-Object { -not $_.draft -and $_.tag_name -match '^v\d+\.\d+\.\d+$' -and ([version]($_.tag_name.Substring(1))) -ge [version]'1.9.4' -and @($_.assets.name) -contains $asset -and @($_.assets.name) -contains 'SHA256SUMS.txt' } | Sort-Object { [version]($_.tag_name.Substring(1)) } -Descending)[0]
    if(-not $release){throw 'No compatible licensed release published yet.'}
    $tag=$release.tag_name
    $dest=Join-Path $root $tag
    $entry=if($role -eq 'admin'){'run-admin.bat'}else{'FishingAuto\run.bat'}
    if(-not (Test-Path -LiteralPath (Join-Path $dest $entry) -PathType Leaf)){
        $stage=Join-Path $root ('stage-'+[guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $stage | Out-Null
        try {
            $base="https://github.com/$repo/releases/download/$tag"
            $zip=Join-Path $stage $asset
            $sum=Join-Path $stage 'SHA256SUMS.txt'
            Invoke-WebRequest -UseBasicParsing -Uri "$base/$asset" -OutFile $zip -TimeoutSec 120
            Invoke-WebRequest -UseBasicParsing -Uri "$base/SHA256SUMS.txt" -OutFile $sum -TimeoutSec 30
            $pattern='^([A-Fa-f0-9]{64})\s+\*?'+[regex]::Escape($asset)+'$'
            $line=@(Get-Content -LiteralPath $sum | Where-Object {$_ -match $pattern})
            if($line.Count -ne 1 -or $line[0] -notmatch $pattern){throw 'Invalid SHA256 manifest'}
            $expected=$Matches[1]
            if((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected){throw 'Checksum mismatch'}
            $out=Join-Path $stage 'app'
            Expand-Archive -LiteralPath $zip -DestinationPath $out
            if(-not (Test-Path -LiteralPath (Join-Path $out $entry) -PathType Leaf)){throw 'Invalid package'}
            if(Test-Path -LiteralPath $dest){throw 'Incomplete version directory. Remove it and retry.'}
            Move-Item -LiteralPath $out -Destination $dest
        } finally {Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue}
    }
    Write-Host "[RUN] $role $tag"
    $run=Join-Path $dest $entry
    Push-Location (Split-Path -Parent $run)
    try { & $run; if($LASTEXITCODE -ne 0){throw "Program exited with code $LASTEXITCODE"} } finally {Pop-Location}
} finally {$lock.Dispose()}
