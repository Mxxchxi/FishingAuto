@echo off
setlocal DisableDelayedExpansion
set "FA_SELF=%~f0"
set "FA_MODE=%~1"
if not "%FA_MODE%"=="" if /i not "%FA_MODE%"=="-Offline" if /i not "%FA_MODE%"=="-Rollback" exit /b 2
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; try { $s=[IO.File]::ReadAllText($env:FA_SELF); $m='#'+'__FA_PS__'; $i=$s.IndexOf($m); if($i -lt 0){throw 'Invalid launcher'}; & ([scriptblock]::Create($s.Substring($i+$m.Length))) -Offline:($env:FA_MODE -eq '-Offline') -Rollback:($env:FA_MODE -eq '-Rollback') } catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%
#__FA_PS__
param([switch]$Offline,[switch]$Rollback)
$ErrorActionPreference='Stop'
$repo='Mxxchxi/FishingAuto'
$root=Join-Path $env:LOCALAPPDATA 'FishingAutoOnline'
New-Item -ItemType Directory -Force -Path $root | Out-Null
$lock=[IO.File]::Open((Join-Path $root 'launcher.lock'),'OpenOrCreate','ReadWrite','None')
function Read-Pointer($name) {
    $p=Join-Path $root $name
    if(Test-Path -LiteralPath $p){$v=(Get-Content -LiteralPath $p -Raw).Trim();if($v -match '^v[0-9]+\.[0-9]+(\.[0-9]+)?$'){return $v}}
    return $null
}
function App-Path($tag){Join-Path (Join-Path $root $tag) 'FishingAuto'}
function Ready($tag){
    if(-not $tag){return $false}
    $app=App-Path $tag
    return ((Test-Path (Join-Path $app 'main.py')) -and (Test-Path (Join-Path $app 'run.bat')) -and ((Test-Path (Join-Path $app '.venv\Scripts\python.exe')) -or (Test-Path (Join-Path $app '.venv-auto\Scripts\python.exe'))))
}
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
function Install-Release($tag){
    $stage=Join-Path $root ('stage-'+[guid]::NewGuid().ToString('N'))
    $dest=Join-Path $root $tag
    New-Item -ItemType Directory -Path $stage | Out-Null
    try{
        $base = "https://github.com/$repo/releases/download/$tag"
        Invoke-WebRequest -UseBasicParsing -Uri "$base/FishingAuto.zip" -OutFile (Join-Path $stage 'FishingAuto.zip')
        Invoke-WebRequest -UseBasicParsing -Uri "$base/SHA256SUMS.txt" -OutFile (Join-Path $stage 'SHA256SUMS.txt')
        $zip=Join-Path $stage 'FishingAuto.zip'
        $expected=(Get-Content (Join-Path $stage 'SHA256SUMS.txt') -Raw).Trim()
        if($expected -notmatch '^([A-Fa-f0-9]{64})\s+\*?FishingAuto\.zip$'){throw 'Invalid checksum manifest'}
        $hash=$Matches[1]
        if((Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash -ne $hash){throw 'SHA256 mismatch'}
        Expand-Archive -LiteralPath $zip -DestinationPath $stage
        if(-not (Test-Path (Join-Path $stage 'FishingAuto\main.py')) -or -not (Test-Path (Join-Path $stage 'FishingAuto\run.bat'))){throw 'Invalid package layout'}
        if(Test-Path $dest){throw 'Version directory already exists; choose a new release tag or remove incomplete version manually.'}
        New-Item -ItemType Directory -Path $dest | Out-Null
        try{
            Move-Item -LiteralPath (Join-Path $stage 'FishingAuto') -Destination $dest
            $app=App-Path $tag
            Push-Location $app
            try{& (Join-Path $app 'run.bat') --check-only | Out-Host; if($LASTEXITCODE -ne 0){throw 'Dependency check failed'}}finally{Pop-Location}
            if(-not (Ready $tag)){throw 'Installed files incomplete'}
        }catch{Remove-Item -LiteralPath $dest -Recurse -Force;throw}
    }finally{Remove-Item -LiteralPath $stage -Recurse -Force}
}
try{
    $current=Read-Pointer 'current.txt'
    $previous=Read-Pointer 'previous.txt'
    $shared=Join-Path $root 'config.json'
    if($current){
        $oldConfig=Join-Path (App-Path $current) 'config.json'
        if(Test-Path $oldConfig){Copy-Item -LiteralPath $oldConfig -Destination $shared -Force}
    }
    $selected=$current
    if($Rollback){
        if(-not (Ready $previous)){throw 'No previous working version is cached.'}
        $selected=$previous
    }elseif(-not $Offline){
        try{
            $releases = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases" -Headers @{'User-Agent'='FishingAuto-Launcher';'Accept'='application/vnd.github+json'} -TimeoutSec 30
            $release = $releases | Where-Object { -not $_.draft -and -not $_.prerelease -and $_.assets.name -contains 'FishingAuto.zip' -and $_.assets.name -contains 'SHA256SUMS.txt' } | Select-Object -First 1
            if (-not $release) { throw 'No compatible public Python release found.' }
            $tag = [string]$release.tag_name
            if($tag -notmatch '^v[0-9]+\.[0-9]+(\.[0-9]+)?$'){throw 'Unsupported release tag'}
            if(-not (Ready $tag)){Install-Release $tag}
            $selected=$tag
        }catch{
            Write-Warning $_.Exception.Message
            if(-not (Ready $current)){throw 'No working local version. Publish a compatible public release.'}
            Write-Host '[OFFLINE] Using cached version.'
        }
    }
    if(-not (Ready $selected)){throw 'No usable cached version.'}
    $app=App-Path $selected
    if(Test-Path $shared){Copy-Item -LiteralPath $shared -Destination (Join-Path $app 'config.json') -Force}
    $python=Join-Path $app '.venv\Scripts\python.exe'
    $alt=Join-Path $app '.venv-auto\Scripts\python.exe'
    if(Test-Path $alt){$python=$alt}
    if($selected -ne $current -and (Ready $current)){Set-Content (Join-Path $root 'previous.txt') $current -Encoding ascii}
    Set-Content (Join-Path $root 'current.txt') $selected -Encoding ascii
    Write-Host "[RUN] FishingAuto $selected"
    Push-Location $app
    try{
        & $python main.py
        if($LASTEXITCODE -ne 0){throw "FishingAuto exited with code $LASTEXITCODE. Run with -Rollback to use the previous version."}
    }finally{
        if(Test-Path (Join-Path $app 'config.json')){Copy-Item -LiteralPath (Join-Path $app 'config.json') -Destination $shared -Force}
        Pop-Location
    }
}finally{$lock.Dispose()}
