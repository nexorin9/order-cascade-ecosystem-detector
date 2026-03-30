#Requires -Version 5.1

param(
    [string]$Command,
    [string]$InputFile,
    [string]$Output,
    [ValidateSet('json', 'markdown', 'html')][string]$Format = 'json',
    [switch]$DryRun,
    [ValidateSet('no_execution', 'no_result', 'no_progression', 'time_inversion')][string]$BreakpointType,
    [string]$PatientId,
    [string]$Department,
    [ValidateSet('python', 'node')][string]$CliType
)

$ErrorActionPreference = 'Stop'

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir

$script:cliArgs = @()

function Write-Info($message) {
    Write-Host "[INFO] $message" -ForegroundColor Green
}

function Write-Warn($message) {
    Write-Host "[WARN] $message" -ForegroundColor Yellow
}

function Write-Err($message) {
    Write-Host "[ERROR] $message" -ForegroundColor Red
}

function Detect-Python {
    $pythonCmd = $null

    try {
        $result = Get-Command python3 -ErrorAction SilentlyContinue
        if ($result) { $pythonCmd = "python3" }
    } catch { }

    if (-not $pythonCmd) {
        try {
            $result = Get-Command python -ErrorAction SilentlyContinue
            if ($result) { $pythonCmd = "python" }
        } catch { }
    }

    if (-not $pythonCmd) {
        Write-Err "未找到Python，请安装Python 3.10+"
        exit 1
    }

    try {
        $version = & $pythonCmd --version 2>&1
        Write-Info "检测到Python版本: $version"

        if ($version -match "Python (\d+)\.(\d+)") {
            $major = [int]$Matches[1]
            $minor = [int]$Matches[2]
            if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 10)) {
                Write-Err "Python版本需要3.10+，当前版本: $version"
                exit 1
            }
        }
    } catch {
        Write-Err "无法检测Python版本: $_"
        exit 1
    }

    return $pythonCmd
}

function Install-PythonDeps {
    param([string]$PythonCmd)

    Write-Info "安装Python依赖..."
    Set-Location $ProjectDir

    if (Test-Path "requirements.txt") {
        try {
            & $PythonCmd -m pip install -r requirements.txt --quiet
            Write-Info "Python依赖安装完成"
        } catch {
            Write-Warn "pip安装失败: $_"
        }
    } else {
        Write-Warn "未找到requirements.txt，跳过Python依赖安装"
    }
}

function Detect-NodeJs {
    try {
        $result = Get-Command node -ErrorAction SilentlyContinue
        if ($result) {
            $version = & node --version
            Write-Info "检测到Node.js版本: $version"
            return $true
        }
    } catch { }

    Write-Warn "未找到Node.js，将使用Python CLI"
    return $false
}

function Install-NodeJsDeps {
    if (-not $script:HaveNode) { return }

    Write-Info "安装Node.js依赖..."
    $cliDir = Join-Path $ProjectDir "src\cli"

    if (Test-Path (Join-Path $cliDir "package.json")) {
        if (Test-Path (Join-Path $cliDir "node_modules")) {
            Write-Info "Node.js依赖已存在，跳过安装"
        } else {
            try {
                Set-Location $cliDir
                npm install --silent
                Write-Info "Node.js依赖安装完成"
            } catch {
                Write-Warn "npm安装失败: $_"
            }
        }
    } else {
        Write-Warn "未找到package.json，跳过Node.js依赖安装"
    }
}

function Run-PythonCli {
    param([string]$PythonCmd)

    Write-Info "使用Python CLI..."
    Set-Location $ProjectDir

    $env:PYTHONPATH = Join-Path $ProjectDir "src\python"
    $argString = $script:cliArgs -join " "
    $cmd = "$PythonCmd -m order_cascade $argString"
    Write-Info "执行: $cmd"

    Invoke-Expression $cmd
}

function Run-NodeCli {
    Write-Info "使用Node.js CLI..."
    $cliDir = Join-Path $ProjectDir "src\cli"
    Set-Location $cliDir

    if (-not (Test-Path "dist\index.js")) {
        Write-Warn "TypeScript未编译，开始编译..."
        npm run build
    }

    $argString = $script:cliArgs -join " "
    $cmd = "node dist\index.js $argString"
    Write-Info "执行: $cmd"

    Invoke-Expression $cmd
}

function Show-Help {
    Write-Host @"
医嘱级联生态链断裂检测器 CLI
===================================

用法:
  .\bin\cli.ps1 <command> [options]

命令:
  analyze                   分析医嘱数据，检测级联断裂点
  visualize                 生成HTML可视化报告

选项:
  -Command <name>            CLI命令 (analyze/visualize)
  -InputFile <path>         输入文件路径
  -Output <path>             输出文件路径
  -Format <format>           输出格式 (json/markdown/html)
  -DryRun                    干跑模式，不调用LLM
  -BreakpointType <type>     筛选断裂类型
  -PatientId <id>            筛选患者ID
  -Department <name>         筛选科室名称
  -CliType <python|node>     指定使用Python或Node.js CLI

示例:
  .\bin\cli.ps1 -Command analyze -InputFile data/sample_orders.json -DryRun
  .\bin\cli.ps1 -Command visualize -InputFile data/report.json -Output data/report.html
  .\bin\cli.ps1 -Command analyze -InputFile data/sample_orders.json -Department "呼吸科" -DryRun
"@
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  医嘱级联生态链断裂检测器 CLI" -ForegroundColor Cyan
Write-Host "  Order Cascade Ecosystem Detector" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$pythonCmd = Detect-Python
$script:HaveNode = Detect-NodeJs

Install-PythonDeps -PythonCmd $pythonCmd
Install-NodeJsDeps

if (-not $Command) {
    Show-Help
    return
}

if ($Command) { $script:cliArgs += $Command }
if ($InputFile) { $script:cliArgs += "--input"; $script:cliArgs += $InputFile }
if ($Output) { $script:cliArgs += "--output"; $script:cliArgs += $Output }
if ($Format) { $script:cliArgs += "--format"; $script:cliArgs += $Format }
if ($DryRun) { $script:cliArgs += "--dry-run" }
if ($BreakpointType) { $script:cliArgs += "--breakpoint-type"; $script:cliArgs += $BreakpointType }
if ($PatientId) { $script:cliArgs += "--patient-id"; $script:cliArgs += $PatientId }
if ($Department) { $script:cliArgs += "--department"; $script:cliArgs += $Department }

if (-not $CliType) {
    if ($script:HaveNode -and (Test-Path (Join-Path $ProjectDir "src\cli\dist\index.js"))) {
        $CliType = "node"
    } else {
        $CliType = "python"
    }
}

if ($CliType -eq "node") {
    Run-NodeCli
} else {
    Run-PythonCli -PythonCmd $pythonCmd
}
