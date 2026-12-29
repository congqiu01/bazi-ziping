<#
.SYNOPSIS
    Assemble, verify, mirror-deploy, and export the dual-edition `bazi-ziping` plugins:
      - `bazi-ziping-pro`  (practitioner commentary edition)
      - `bazi-ziping-life` (everyday imagery & storytelling edition)
.DESCRIPTION
    Windows PowerShell 5.1 compatible.
    Single core source of truth: .\core\ + .\editions\{pro,life}\
    Each bundled skill ships self-contained with bazi_core.py, its engine script,
    export_docx.py, and its consolidated pure-doctrine references/.
    Local default: deploys `bazi-ziping-pro` enabled and `bazi-ziping-life` with
    "disabled": true (avoiding overlapping triggers; switchable in Plugins Manager).
    Exported ZIP archives always ship BOTH editions enabled (no "disabled" field).
    Never touches config.json and excludes __pycache__, *.pyc, *.pyo.
#>
param(
    [ValidateSet('all', 'pro', 'life')][string]$Edition = 'all',
    [switch]$SkipVerify,
    [switch]$ExportZip,
    [switch]$EnableBothLocally,
    [switch]$RetireLegacyGlobal,
    [string]$PluginsDir = (Join-Path $env:USERPROFILE '.gemini\config\plugins')
)

$ErrorActionPreference = 'Stop'

$SourceRoot = Split-Path -Parent $PSScriptRoot
$CoreRoot = Join-Path $SourceRoot 'core'
$EditionsRoot = Join-Path $SourceRoot 'editions'
$AssetsRoot = Join-Path $SourceRoot 'assets'
$ChangelogFile = Join-Path $SourceRoot 'CHANGELOG.md'
$VerifyScript = Join-Path $PSScriptRoot 'verify_plugin.py'
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Invoke-PluginVerify {
    param([Parameter(Mandatory = $true)][string]$TargetRoot)
    if ($SkipVerify) {
        Write-Host "[SKIP] Verification skipped for $TargetRoot"
        return
    }
    Write-Host "`n>>> Verifying plugin at: $TargetRoot"
    & python -B $VerifyScript --plugin-root $TargetRoot
    if ($LASTEXITCODE -ne 0) {
        throw "verify_plugin.py failed for $TargetRoot (exit code $LASTEXITCODE)."
    }
}

function Copy-CleanFile {
    param(
        [Parameter(Mandatory = $true)][string]$From,
        [Parameter(Mandatory = $true)][string]$To
    )
    if (-not (Test-Path -LiteralPath $From)) {
        throw "Required source file missing: $From"
    }
    $parent = Split-Path -Parent $To
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    Copy-Item -LiteralPath $From -Destination $To -Force
}

function Copy-CleanTree {
    param(
        [Parameter(Mandatory = $true)][string]$FromDir,
        [Parameter(Mandatory = $true)][string]$ToDir
    )
    if (Test-Path -LiteralPath $ToDir) {
        Remove-Item -LiteralPath $ToDir -Recurse -Force
    }
    New-Item -ItemType Directory -Path $ToDir -Force | Out-Null

    Get-ChildItem -LiteralPath $FromDir -Force | ForEach-Object {
        if ($_.PSIsContainer) {
            if ($_.Name -eq '__pycache__') { return }
            Copy-CleanTree -FromDir $_.FullName -ToDir (Join-Path $ToDir $_.Name)
        } else {
            $ext = $_.Extension.ToLowerInvariant()
            if ($ext -eq '.pyc' -or $ext -eq '.pyo') { return }
            Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $ToDir $_.Name) -Force
        }
    }
}

function Copy-SkillBundle {
    param(
        [Parameter(Mandatory = $true)][string]$EdDir,
        [Parameter(Mandatory = $true)][string]$StageDir,
        [Parameter(Mandatory = $true)][string]$SkillName,
        [Parameter(Mandatory = $true)][string]$RefSubdir,
        [Parameter(Mandatory = $true)][string]$EngineScript
    )
    $dst = Join-Path $StageDir "skills\$SkillName"
    Copy-CleanFile -From (Join-Path $EdDir "skills\$SkillName\SKILL.md") -To (Join-Path $dst 'SKILL.md')
    Copy-CleanFile -From (Join-Path $CoreRoot 'scripts\bazi_core.py') -To (Join-Path $dst 'scripts\bazi_core.py')
    Copy-CleanFile -From (Join-Path $CoreRoot "scripts\$EngineScript") -To (Join-Path $dst "scripts\$EngineScript")
    Copy-CleanFile -From (Join-Path $CoreRoot 'scripts\export_docx.py') -To (Join-Path $dst 'scripts\export_docx.py')
    Copy-CleanFile -From (Join-Path $CoreRoot 'scripts\export_html.py') -To (Join-Path $dst 'scripts\export_html.py')
    Get-ChildItem -LiteralPath (Join-Path $CoreRoot "references\$RefSubdir") -Filter '*.md' | ForEach-Object {
        Copy-CleanFile -From $_.FullName -To (Join-Path $dst "references\$($_.Name)")
    }
}

function Build-EditionStage {
    param(
        [Parameter(Mandatory = $true)][string]$Ed,
        [Parameter(Mandatory = $true)][string]$StageDir
    )
    if (Test-Path -LiteralPath $StageDir) {
        Remove-Item -LiteralPath $StageDir -Recurse -Force
    }
    New-Item -ItemType Directory -Path $StageDir -Force | Out-Null

    $edDir = Join-Path $EditionsRoot $Ed
    Copy-CleanFile -From (Join-Path $edDir 'plugin.json') -To (Join-Path $StageDir 'plugin.json')
    Copy-CleanFile -From (Join-Path $edDir 'README.md') -To (Join-Path $StageDir 'README.md')
    Copy-CleanFile -From $ChangelogFile -To (Join-Path $StageDir 'CHANGELOG.md')
    $licenseFile = Join-Path $SourceRoot 'LICENSE'
    if (Test-Path -LiteralPath $licenseFile) {
        Copy-CleanFile -From $licenseFile -To (Join-Path $StageDir 'LICENSE')
    }
    Copy-CleanTree -FromDir $AssetsRoot -ToDir (Join-Path $StageDir 'assets')

    Copy-SkillBundle -EdDir $edDir -StageDir $StageDir -SkillName "bazi-natal-$Ed" -RefSubdir 'natal' -EngineScript 'bazi_chart.py'
    Copy-SkillBundle -EdDir $edDir -StageDir $StageDir -SkillName "bazi-luck-$Ed" -RefSubdir 'luck' -EngineScript 'bazi_luck.py'
    Copy-SkillBundle -EdDir $edDir -StageDir $StageDir -SkillName "bazi-synastry-$Ed" -RefSubdir 'synastry' -EngineScript 'bazi_synastry.py'
}

function Set-PluginDisabledFlag {
    param(
        [Parameter(Mandatory = $true)][string]$ManifestPath,
        [Parameter(Mandatory = $true)][bool]$DisabledValue
    )
    $raw = [System.IO.File]::ReadAllText($ManifestPath, [System.Text.Encoding]::UTF8)
    $obj = $raw | ConvertFrom-Json
    if ($obj.PSObject.Properties['disabled']) {
        $obj.disabled = $DisabledValue
    } else {
        $obj | Add-Member -MemberType NoteProperty -Name 'disabled' -Value $DisabledValue
    }
    $outJson = $obj | ConvertTo-Json -Depth 6
    [System.IO.File]::WriteAllText($ManifestPath, $outJson + "`n", $Utf8NoBom)
}

$Targets = if ($Edition -eq 'all') { @('pro', 'life') } else { @($Edition) }
$StageBase = Join-Path $env:TEMP ("bazi-ziping-build-" + [Guid]::NewGuid().ToString('N'))

try {
    foreach ($ed in $Targets) {
        $pkgName = "bazi-ziping-$ed"
        $stageDir = Join-Path $StageBase $pkgName
        $globalDir = Join-Path $PluginsDir $pkgName

        Write-Host "`n============================================================"
        Write-Host " Building edition: $pkgName"
        Write-Host "============================================================"
        Build-EditionStage -Ed $ed -StageDir $stageDir
        Invoke-PluginVerify -TargetRoot $stageDir

        Write-Host "`n>>> Deploying $pkgName -> $globalDir"
        if (Test-Path -LiteralPath $globalDir) {
            Remove-Item -LiteralPath $globalDir -Recurse -Force
        }
        Copy-CleanTree -FromDir $stageDir -ToDir $globalDir

        if ($ed -eq 'life' -and -not $EnableBothLocally) {
            Write-Host ">>> Setting local default disabled=true in $globalDir\plugin.json (exported ZIP remains enabled)"
            Set-PluginDisabledFlag -ManifestPath (Join-Path $globalDir 'plugin.json') -DisabledValue $true
        }

        Invoke-PluginVerify -TargetRoot $globalDir

        if ($ExportZip) {
            $manifest = [System.IO.File]::ReadAllText((Join-Path $stageDir 'plugin.json'), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
            $version = $manifest.version
            $parentDir = Split-Path -Parent $SourceRoot
            $zipPath = Join-Path $parentDir "$pkgName-v$version.zip"
            if (Test-Path -LiteralPath $zipPath) {
                Remove-Item -LiteralPath $zipPath -Force
            }
            Compress-Archive -Path $stageDir -DestinationPath $zipPath -Force
            $zipInfo = Get-Item -LiteralPath $zipPath
            Write-Host "`n>>> Exported release archive: $($zipInfo.FullName) ($($zipInfo.Length) bytes)"
        }
    }

    if ($RetireLegacyGlobal) {
        $legacyDir = Join-Path $PluginsDir 'bazi-ziping'
        if (Test-Path -LiteralPath $legacyDir) {
            Remove-Item -LiteralPath $legacyDir -Recurse -Force
            Write-Host "`n>>> Retired legacy global plugin directory: $legacyDir"
        } else {
            Write-Host "`n>>> Legacy global plugin directory already absent: $legacyDir"
        }
    }
} finally {
    if (Test-Path -LiteralPath $StageBase) {
        Remove-Item -LiteralPath $StageBase -Recurse -Force
    }
}

Write-Host "`n[DONE] bazi-ziping dual-edition sync completed successfully."
