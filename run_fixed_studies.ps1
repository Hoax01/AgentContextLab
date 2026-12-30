param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('qwen', 'codex')]
    [string]$Engine,
    [ValidateSet('primary', 'context', 'calibration', 'integration')]
    [string[]]$Suite = @('primary'),
    [string]$Python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe',
    [string]$Model = 'gpt-6-luna',
    [string]$Output = 'studies\reproduction'
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:TEMP = Join-Path $PSScriptRoot 'tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null

function Invoke-FixedStudy {
    param([string]$Manifest, [string]$Name, [int]$Trials, [int]$Seed, [string[]]$Variants)
    $destination = Join-Path $Output "$Engine\$Name"
    if ($Engine -eq 'qwen') {
        $arguments = @('-B', 'examples\direct_study\run.py', '--trust-repo', '--trials', "$Trials",
            '--seed', "$Seed", '--output', $destination)
    } else {
        $arguments = @('-B', '-m', 'agentlab.study', '--trust-repo', '--engine', 'codex',
            '--windows-sandbox', 'unelevated', '--model', $Model, '--trials', "$Trials",
            '--seed', "$Seed", '--timeout', '180', '--output', $destination)
    }
    if ($Manifest) { $arguments += @('--manifest', $Manifest) }
    if ($Variants) { $arguments += @('--variants') + $Variants }
    & $Python @arguments
    if ($LASTEXITCODE -ne 0) { throw "Study failed $Name" }
}

if ($Suite -contains 'primary') {
    if ($Engine -eq 'qwen') {
        Invoke-FixedStudy '' 'receiptflow' 2 800
    }
    foreach ($task in @('measure', 'rows', 'wrap', 'usage')) {
        $trials = if ($Engine -eq 'codex') { 2 } else { 1 }
        $seed = if ($Engine -eq 'codex') { 600 } else { 900 }
        Invoke-FixedStudy "studies\fixtures\click\$task\manifest.json" "click\$task" $trials $seed
    }
    foreach ($task in @('text', 'base64', 'decode', 'encode')) {
        $version = if ($task -eq 'encode') { 'itsdangerous-v2' } else { 'itsdangerous' }
        $trials = if ($task -eq 'encode') { 2 } else { 1 }
        $seed = if ($task -eq 'encode') { 1500 } elseif ($Engine -eq 'codex') { 700 } else { 900 }
        Invoke-FixedStudy "studies\fixtures\$version\$task\manifest.json" "itsdangerous\$task" $trials $seed
    }
}
if ($Suite -contains 'context') {
    $tasks = if ($Engine -eq 'codex') { @('measure', 'wrap') } else { @('measure', 'rows', 'wrap', 'usage') }
    $seed = if ($Engine -eq 'codex') { 1300 } else { 1200 }
    foreach ($task in $tasks) {
        Invoke-FixedStudy "studies\fixtures\click-context-v3\$task\manifest.json" "context\$task" 1 $seed @(
            'baseline', 'aa', 'concise', 'long_flow', 'long_bullets', 'long_front', 'long_back')
    }
}
if ($Suite -contains 'calibration') {
    if ($Engine -ne 'qwen') { throw 'Calibration is defined for Qwen' }
    foreach ($task in @('normalize_label', 'bounded_count', 'in_window', 'display_name')) {
        Invoke-FixedStudy "studies\fixtures\calibration\$task\manifest.json" "calibration\$task" 2 1000
    }
}
if ($Suite -contains 'integration') {
    if ($Engine -ne 'codex') { throw 'Integration is defined for Codex' }
    Invoke-FixedStudy 'studies\fixtures\click-integration-v2\manifest.json' 'integration' 3 1600
}
