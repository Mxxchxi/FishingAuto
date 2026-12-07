@echo off
setlocal DisableDelayedExpansion
set "FA_SELF=%~f0"
set "FISHINGAUTO_KEY_FILE=%~dp0key.txt"
set "FA_ROLE=user"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; try { $s=[IO.File]::ReadAllText($env:FA_SELF); $m='#'+'__FA_PS__'; $i=$s.IndexOf($m); if($i -lt 0){throw 'Invalid launcher'}; & ([scriptblock]::Create($s.Substring($i+$m.Length))) } catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%
#__FA_PS__
$ErrorActionPreference='Stop'
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
$repo='Mxxchxi/FishingAuto'
$role=$env:FA_ROLE
$desktopOnly=$env:FA_DESKTOP_ONLY -eq '1'
function Get-Asset($tag) {
    if($role -eq 'admin'){return 'FishingAuto-Admin.zip'}
    if($tag -match '^v1\.\d{2,}$'){return ('FishingAuto_V'+$tag.Substring(1)+'.zip')}
    return 'FishingAuto.zip'
}
$root=Join-Path $env:LOCALAPPDATA ('FishingAutoLicensed\'+$role)
New-Item -ItemType Directory -Force -Path $root | Out-Null
$lock=[IO.File]::Open((Join-Path $root 'launcher.lock'),'OpenOrCreate','ReadWrite','None')
try {
    Write-Host '[CHECK] GitHub licensed releases'
    $releases=Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases?per_page=100" -Headers @{'User-Agent'='FishingAuto-Launcher';'Accept'='application/vnd.github+json';'Cache-Control'='no-cache'} -TimeoutSec 30
    $release=@($releases | Where-Object { -not $_.draft -and (-not $desktopOnly -or $_.tag_name -match '^v1\.\d{2,}$') -and $_.tag_name -match '^v\d+\.\d+(\.\d+)?$' -and ([version]($_.tag_name.Substring(1))) -ge [version]'1.9.6' -and @($_.assets.name) -contains (Get-Asset $_.tag_name) -and @($_.assets.name) -contains 'SHA256SUMS.txt' } | Sort-Object { [version]($_.tag_name.Substring(1)) } -Descending)[0]
    if(-not $release){
        if($desktopOnly -and $env:FA_DESKTOP_DIR){
            $folders=@($env:FA_DESKTOP_DIR, (Join-Path $env:FA_DESKTOP_DIR 'FishingAuto'))
            $folders+=@(Get-ChildItem -LiteralPath $env:FA_DESKTOP_DIR -Directory |
                Where-Object {$_.Name -match '^FishingAuto_V1\.\d{2,}$'} |
                Sort-Object {[version]($_.Name.Substring('FishingAuto_V'.Length))} -Descending |
                ForEach-Object {$_.FullName})
            foreach($folder in $folders){
                $local=Join-Path $folder 'FishingAuto.exe'
                $runtime=Join-Path $folder '_internal'
                if((Test-Path -LiteralPath $local -PathType Leaf) -and (Test-Path -LiteralPath $runtime -PathType Container)){
                    Write-Host '[RUN] Local FishingAuto executable'
                    $proc=Start-Process -FilePath $local -WorkingDirectory $folder -Wait -PassThru
                    exit $proc.ExitCode
                }
            }
            throw 'No desktop release on GitHub. Extract FishingAuto first, then place AutoFish.exe beside FishingAuto.exe or beside its extracted folder.'
        }
        throw 'No compatible licensed release published yet.'
    }
    $tag=$release.tag_name
    $asset=Get-Asset $tag
    $frozen=($role -eq 'user' -and $tag -match '^v1\.\d{2,}$')
    $dest=Join-Path $root $tag
    $entry=if($role -eq 'admin'){'run-admin.bat'}elseif($frozen){'FishingAuto_V'+$tag.Substring(1)+'\FishingAuto.exe'}else{'FishingAuto\run.bat'}
    Write-Host "[LATEST] $tag"
    $marker=if($role -eq 'admin'){'release_version.py'}elseif($frozen){'FishingAuto_V'+$tag.Substring(1)+'\VERSION.txt'}else{'FishingAuto\release_version.py'}
    function Test-PackageVersion([string]$folder) {
        if(-not (Test-Path -LiteralPath (Join-Path $folder $entry) -PathType Leaf)){return $false}
        $file=Join-Path $folder $marker
        if(-not (Test-Path -LiteralPath $file -PathType Leaf)){return $false}
        $expected=if($frozen){$tag.Substring(1)}else{'VERSION = "'+$tag.Substring(1)+'"'}
        return ([IO.File]::ReadAllText($file).Trim() -eq $expected)
    }
    if(-not (Test-PackageVersion $dest)){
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
            if(-not (Test-PackageVersion $out)){throw 'Downloaded package version does not match release tag'}
            $backup=$null
            if(Test-Path -LiteralPath $dest){
                $backup=Join-Path $root ($tag+'-backup-'+[guid]::NewGuid().ToString('N'))
                Move-Item -LiteralPath $dest -Destination $backup
            }
            try {
                if($role -eq 'user' -and -not $frozen){
                    $cfg=Join-Path $out 'FishingAuto\config.json'
                    $candidates=@()
                    if($backup){$candidates+=Join-Path $backup 'FishingAuto\config.json'}
                    $candidates+=@(Get-ChildItem -LiteralPath $root -Directory | Where-Object {$_.Name -match '^v\d+\.\d+\.\d+$'} | Sort-Object { [version]($_.Name.Substring(1)) } -Descending | ForEach-Object {Join-Path $_.FullName 'FishingAuto\config.json'})
                    foreach($old in $candidates){if(Test-Path -LiteralPath $old -PathType Leaf){Copy-Item -LiteralPath $old -Destination $cfg -Force;break}}
                }
                Move-Item -LiteralPath $out -Destination $dest
            } catch {
                if($backup -and -not (Test-Path -LiteralPath $dest)){Move-Item -LiteralPath $backup -Destination $dest}
                throw
            }
        } finally {Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue}
    }
    Write-Host "[RUN] $role $tag"
    Write-Host "[PATH] $dest"
    $run=Join-Path $dest $entry
    Push-Location (Split-Path -Parent $run)
    try { if($frozen){$proc=Start-Process -FilePath $run -Wait -PassThru;if($proc.ExitCode -ne 0){throw "Program exited with code $($proc.ExitCode)"}}else{& $run;if($LASTEXITCODE -ne 0){throw "Program exited with code $LASTEXITCODE"}} } finally {Pop-Location}
} finally {$lock.Dispose()}
