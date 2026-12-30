param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('codex', 'qwen', 'codex-direct')]
    [string]$Engine,
    [int]$Trials = 2,
    [int]$Seed = 7100,
    [string]$Python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe',
    [string]$Model = 'gpt-6-luna',
    [switch]$StartLocalServer
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:TEMP = Join-Path $PSScriptRoot 'tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
$variants = @('baseline', 'aa', 'sections', 'narrative', 'descriptive', 'prohibitive',
    'conditional', 'expanded', 'noisy', 'stale', 'no_context')
$tasks = @('measure', 'rows', 'text', 'display_name')
if ($Engine -eq 'codex') { $tasks += 'alignment' }
$server = $null
try {
    if ($Engine -ne 'codex') {
        $healthy = $false
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:19003/health' -TimeoutSec 3
            $healthy = $health.status -eq 'ok'
        } catch {}
        if (-not $healthy -and $StartLocalServer) {
            $server = Start-Process -FilePath 'E:\SteamCloudSmokeTest\llama\llama-server.exe' `
                -ArgumentList @('-m', 'E:\SteamCloudSmokeTest\qwen.gguf', '--host', '127.0.0.1',
                    '--port', '19003', '-c', '8192', '-np', '1') -WindowStyle Hidden -PassThru `
                -RedirectStandardOutput (Join-Path $PSScriptRoot 'four-server-out.log') `
                -RedirectStandardError (Join-Path $PSScriptRoot 'four-server-error.log')
            for ($i = 0; $i -lt 90 -and -not $healthy; $i++) {
                if ($server.HasExited) { throw 'Local server exited' }
                Start-Sleep -Seconds 2
                try {
                    $health = Invoke-RestMethod 'http://127.0.0.1:19003/health' -TimeoutSec 3
                    $healthy = $health.status -eq 'ok'
                } catch {}
            }
        }
        if (-not $healthy) { throw 'Start the local Qwen server or pass -StartLocalServer' }
    }
    foreach ($task in $tasks) {
        $manifest = "studies\fixtures\four-study-v3\$task\manifest.json"
        if (-not (Test-Path $manifest)) { throw 'Build the v3 fixtures first' }
        if ($Engine -eq 'codex') {
            $arguments = @('-B', '-m', 'agentlab.study', '--trust-repo', '--engine', 'codex',
                '--windows-sandbox', 'unelevated', '--model', $Model, '--manifest', $manifest,
                '--variants') + $variants + @('--trials', "$Trials", '--seed', "$Seed", '--timeout', '180',
                '--output', "studies\four-codex-v3\$task")
        } elseif ($Engine -eq 'qwen') {
            $arguments = @('-B', 'examples\four_study\qwen.py', '--trust-repo', '--manifest', $manifest,
                '--variants') + $variants + @('--trials', "$Trials", '--seed', "$Seed",
                '--output', "studies\four-qwen-v3\$task")
        } else {
            $env:FOUR_CODEX_MODEL = $Model
            $arguments = @('-B', 'examples\four_study\codex_direct.py', '--trust-repo', '--manifest', $manifest,
                '--variants') + $variants + @('--trials', "$Trials", '--seed', "$Seed",
                '--token-budget', '200000', '--output', "studies\four-codex-direct-v3\$task")
        }
        & $Python @arguments
        if ($LASTEXITCODE -ne 0) { throw "Study failed for $task" }
    }
} finally {
    if ($null -ne $server -and -not $server.HasExited) { Stop-Process -Id $server.Id }
}
