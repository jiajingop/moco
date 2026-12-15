# MOCO 依赖安装器 1.1.3（全并行版）
#   1) 先检测 MOCO 装在哪、现在跑没跑，自动停掉占文件的进程；
#   2) 对着 wheels_manifest.txt 查缺哪些包，缺的**多路并行下载**（多镜像轮换，下不动自动换源）；
#   3) 小件**多路并行安装**，torch / torchaudio 挪到最后单独装；
#   4) 已经装过的包自动跳过，重跑不重复装；
#   5) 判断成败一律看文件落地，不看进程退出码（退出码在 -PassThru 下常是空的，会误报）。
$ErrorActionPreference = 'Continue'
$env:PYTHONIOENCODING = 'utf-8'

$PKG      = Split-Path -Parent $MyInvocation.MyCommand.Path
$WHEELS   = Join-Path $PKG 'wheels'
$MANIFEST = Join-Path $PKG 'wheels_manifest.txt'

# 并行几路：默认 4 路（按核数在 2~4 之间收），想改就 set MOCO_WORKERS=8
$WORKERS = [Math]::Max(2, [Math]::Min(4, [Environment]::ProcessorCount))
if ($env:MOCO_WORKERS -and [int]$env:MOCO_WORKERS -gt 0) { $WORKERS = [int]$env:MOCO_WORKERS }

$MIRRORS = @(
    'https://mirrors.aliyun.com/pypi/simple',
    'https://pypi.tuna.tsinghua.edu.cn/simple',
    'https://mirrors.cloud.tencent.com/pypi/simple',
    'https://pypi.org/simple'
)
$TORCH_INDEX = 'https://download.pytorch.org/whl/cu128'

function Line($t = '') { Write-Host $t }
# 列表文件统一 UTF-8 无 BOM：PS5.1 的 Set-Content -Encoding UTF8 会带 BOM，pip 读 requirements 会报错
function Write-ListFile($path, $lines) {
    [System.IO.File]::WriteAllLines($path, [string[]]@($lines), (New-Object System.Text.UTF8Encoding($false)))
}
function Get-Part($manifestLine, $idx) {
    $p = $manifestLine -split '\|', 2
    if ($p.Count -lt 2) { return $null }
    return $p[$idx].Trim()
}

Line '============================================================'
Line '  MOCO 依赖安装器 1.1.3（多路并行下载 + 多路并行安装）'
Line "  轮子目录：$WHEELS"
Line "  并行路数：$WORKERS"
Line '============================================================'
Line ''

if (-not (Test-Path $WHEELS)) { Line '[x] 缺 wheels 目录，请完整解压压缩包后再运行。'; exit 1 }
New-Item -ItemType Directory -Force -Path $WHEELS | Out-Null

# ---------- 0. 对照清单查缺 ----------
$need = @()
if (Test-Path $MANIFEST) {
    $need = @(Get-Content $MANIFEST | Where-Object { $_.Trim() -and $_ -notmatch '^\s*#' })
} else {
    Line '[!] 没有 wheels_manifest.txt，只能按 wheels 里现有的文件装（缺什么没法预判）。'
}
$missing = @()
foreach ($n in $need) {
    $f = Get-Part $n 1
    if (-not $f) { continue }
    $p = Join-Path $WHEELS $f
    if (-not (Test-Path $p)) { $missing += $n }
    elseif ((Get-Item $p).Length -lt 1024) { $missing += $n }
}
Line ("[i] 清单 {0} 个包：本地已有 {1} 个，缺 {2} 个" -f $need.Count, ($need.Count - $missing.Count), $missing.Count)
if ($missing.Count -gt 0) {
    Line '    缺的是：'
    $missing | ForEach-Object { Line ("      - " + (Get-Part $_ 1)) }
}
Line ''

# ---------- 1. 找 MOCO ----------
$appDir  = $null
$running = $null

# set MOCO_APP_DIR=D:\MOCOAI 直接指定，跳过所有探测（客服/测试用）
if ($env:MOCO_APP_DIR -and ((Test-Path (Join-Path $env:MOCO_APP_DIR 'MOCOAI.exe')) -or (Test-Path (Join-Path $env:MOCO_APP_DIR 'engine\python.exe')))) {
    $appDir = $env:MOCO_APP_DIR.Trim('"').Trim().TrimEnd('\')
    Line "[i] 用 MOCO_APP_DIR 指定：$appDir"
}

# 1.1 名字叫 MOCOAI.exe 且正在跑
if (-not $appDir) {
    $proc = Get-CimInstance Win32_Process -Filter "Name='MOCOAI.exe'" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($proc -and $proc.ExecutablePath) {
        $running = $proc.ExecutablePath
        $appDir  = Split-Path -Parent $proc.ExecutablePath
    }
}

# 1.2 注册表里的安装位置
if (-not $appDir) {
    $keys = @(
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($k in $keys) {
        $hit = Get-ItemProperty $k -ErrorAction SilentlyContinue |
               Where-Object { $_.DisplayName -like '*MOCO*' } | Select-Object -First 1
        if ($hit) {
            if ($hit.InstallLocation -and (Test-Path (Join-Path $hit.InstallLocation 'MOCOAI.exe'))) {
                $appDir = $hit.InstallLocation; break
            }
            if ($hit.DisplayIcon) {
                $p = $hit.DisplayIcon.Split(',')[0].Trim('"')
                if (Test-Path $p) { $appDir = Split-Path -Parent $p; break }
            }
        }
    }
}

# 1.3 常见目录
if (-not $appDir) {
    $cands = @(
        'D:\MOCOAI',
        'C:\Program Files\MOCOAI',
        "$env:LOCALAPPDATA\Programs\MOCOAI",
        'E:\MOCOAI',
        'F:\MOCOAI',
        'C:\MOCOAI'
    )
    foreach ($c in $cands) { if (Test-Path (Join-Path $c 'MOCOAI.exe')) { $appDir = $c; break } }
}

# 1.4 实在找不到就问
if (-not $appDir) {
    Line '[!] 没自动找到 MOCO。把 MOCOAI.exe 所在的文件夹路径粘进来（资源管理器里右键“复制文件地址”），回车：'
    $in = Read-Host '文件夹'
    if ($in) { $appDir = $in.Trim('"').Trim().TrimEnd('\') }
    if (-not ($appDir -and (Test-Path (Join-Path $appDir 'MOCOAI.exe')))) {
        Line '[x] 没给出有效目录（这里没有 MOCOAI.exe）。'; exit 1
    }
}

$appDir = $appDir.TrimEnd('\')
$PY = Join-Path $appDir 'engine\python.exe'

Line "[i] MOCO 目录：$appDir"
if ($running) { Line "[i] 正在运行：$running" } else { Line '[i] 当前没有在运行' }
Line ''

while (-not (Test-Path $PY)) {
    Line '[!] 这个目录里还没有便携 Python（engine\python.exe）。'
    Line '    先打开 MOCO 的“环境与模型检测”，点“一键装运行库”，装好再回来跑这个。'
    Line '    如果 MOCO 其实装在别的文件夹，直接把那个文件夹粘进来：'
    $in = Read-Host '文件夹（直接回车退出）'
    if (-not $in) { exit 1 }
    $appDir = $in.Trim('"').Trim().TrimEnd('\')
    $PY = Join-Path $appDir 'engine\python.exe'
}

$ENG = Split-Path -Parent $PY
$SP  = Join-Path $ENG 'Lib\site-packages'

# ---------- 2. 关掉占着文件的进程 ----------
Line '[1/5] 关闭正在运行的 MOCO / 后台 Python ...'
$killed = 0
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($appDir, 'OrdinalIgnoreCase') } |
    ForEach-Object {
        Line ("      停 {0} (PID {1})" -f $_.Name, $_.ProcessId)
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        $killed++
    }
if ($killed -eq 0) { Line '      没有需要关的进程' }
Start-Sleep -Seconds 2

# ---------- 3. 便携 Python 没带 pip 就先就地引导 ----------
$pth = Join-Path $ENG 'python310._pth'
if ((Test-Path $pth) -and ((Get-Content $pth -Raw) -notmatch 'Lib\\site-packages')) {
    $c = (Get-Content $pth -Raw).TrimEnd() + "`r`nLib\site-packages`r`n"
    try { [System.IO.File]::WriteAllText($pth, $c, (New-Object System.Text.UTF8Encoding($false))) } catch { }
}
& $PY -m pip --version *> $null
if ($LASTEXITCODE -ne 0) {
    Line ''
    Line '[i] 这个便携 Python 还没带 pip，先用包里的 pip / setuptools 轮子就地引导（不联网）...'
    New-Item -ItemType Directory -Force -Path $SP | Out-Null
    $boot = @()
    foreach ($pat in @('pip-*none-any.whl', 'pip-*.whl', 'setuptools-*.whl')) {
        $boot += @(Get-ChildItem $WHEELS -Filter $pat | Select-Object -First 1)
    }
    $boot = @($boot | Where-Object { $_ } | Sort-Object Name -Unique)
    if (-not ($boot | Where-Object { $_.Name -like 'pip-*' })) {
        Line '[x] wheels 里没有 pip 的 wheel，没法引导 pip。请把 pip-*.whl 放进 wheels 再试。'
        exit 1
    }
    foreach ($w in $boot) { & $PY -m zipfile -e $w.FullName $SP }
    & $PY -m pip --version *> $null
    if ($LASTEXITCODE -ne 0) { Line '[x] pip 引导失败；把上面这段发给豆包。'; exit 1 }
    Line ('[i] pip 就绪：' + ((& $PY -m pip --version) -join ' '))
}

$work = Join-Path $env:TEMP ("moco_dep_" + [guid]::NewGuid().ToString('N').Substring(0, 6))
New-Item -ItemType Directory -Force -Path $work | Out-Null

# ---------- 4. 缺的包：多路并行下载 ----------
if ($missing.Count -gt 0) {
    Line ''
    Line ("[2/5] 补下载缺失的 {0} 个包（{1} 路同时下，镜像自动换）..." -f $missing.Count, $WORKERS)

    $groups = @()
    for ($i = 0; $i -lt $WORKERS; $i++) { $groups += , @() }
    $k = 0
    foreach ($m in $missing) { $groups[$k % $WORKERS] += $m; $k++ }

    $dl = @()
    for ($i = 0; $i -lt $groups.Count; $i++) {
        if ($groups[$i].Count -eq 0) { continue }
        $specFile = Join-Path $work ("dl$i.txt")
        Write-ListFile $specFile ($groups[$i] | ForEach-Object { Get-Part $_ 0 })
        $mirror = $MIRRORS[$i % $MIRRORS.Count]
        $idxArgs = @()
        if (($groups[$i] | Where-Object { $_ -match '^torch' }).Count -gt 0) {
            $idxArgs = @('--extra-index-url', $TORCH_INDEX)
        }
        $dlArgs = @('-m', 'pip', 'download', '--no-deps', '--only-binary=:all:', '--disable-pip-version-check',
                    '--timeout', '30', '--retries', '2', '-i', $mirror) + $idxArgs + @('-d', $WHEELS, '-r', $specFile)
        $dl += [pscustomobject]@{
            Idx  = $i
            N    = $groups[$i].Count
            Mir  = $mirror
            Specs = ($groups[$i] | ForEach-Object { Get-Part $_ 0 })
            Files = ($groups[$i] | ForEach-Object { Get-Part $_ 1 })
            Proc = Start-Process -FilePath $PY -NoNewWindow -PassThru -ArgumentList $dlArgs `
                     -RedirectStandardOutput (Join-Path $work "dl$i.out") -RedirectStandardError (Join-Path $work "dl$i.err")
        }
    }
    Line ("      {0} 路已开下（每路 {1} 个）" -f $dl.Count, (($dl | ForEach-Object { $_.N }) -join '/'))

    $t0 = Get-Date
    while (@($dl | Where-Object { -not $_.Proc.HasExited }).Count -gt 0) {
        Start-Sleep -Seconds 3
        $n = @(Get-ChildItem $WHEELS -File).Count
        Line ("      {0:hh\:mm\:ss}  轮子已到 {1} 个（目标 {2}）" -f ((Get-Date) - $t0), $n, $need.Count)
    }
    foreach ($r in $dl) { try { $r.Proc.WaitForExit() } catch { } }

    # 补齐：按文件在不在判断，缺的换镜像串行补下
    $noDl = @()
    foreach ($n in $missing) {
        $f = Get-Part $n 1
        if (Test-Path (Join-Path $WHEELS $f)) { continue }
        $spec = Get-Part $n 0
        $ok = $false
        foreach ($mir in $MIRRORS) {
            $one = Join-Path $work ('one_' + [guid]::NewGuid().ToString('N').Substring(0, 4) + '.txt')
            Write-ListFile $one @($spec)
            $extra = @()
            if ($spec -match '^torch') { $extra = @('--extra-index-url', $TORCH_INDEX) }
            & $PY -m pip download --no-deps --only-binary=:all: --disable-pip-version-check --timeout 30 --retries 3 `
                 -i $mir @extra -d $WHEELS -r $one *> $null
            if (Test-Path (Join-Path $WHEELS $f)) { $ok = $true; break }
        }
        if (-not $ok) { $noDl += $f }
    }
    Line ("      补下载结束，用时 {0:mm\:ss}" -f ((Get-Date) - $t0))
    if ($noDl.Count -gt 0) {
        Line ("      ! 这些还是没下来（网络问题，先装能装的）：")
        $noDl | ForEach-Object { Line ("        - " + $_) }
    }
} else {
    Line ''
    Line '[2/5] 本地 wheels 齐全，跳过下载（全程不联网）。'
}

# ---------- 5. 并行安装：小件先上，torch 最后 ----------
$all = @(Get-ChildItem $WHEELS -Filter '*.whl' | Where-Object { $_.Name -notmatch '^(pip|setuptools|wheel)-' })
$sdists = @(Get-ChildItem $WHEELS -Filter '*.tar.gz')

function Test-Installed($wheelName) {
    $base = $wheelName -replace '\.whl$', ''
    $p = $base -split '-'
    if ($p.Count -lt 2) { return $false }
    $name = ($p[0] -replace '[-_.]+', '_').ToLower()
    $ver  = $p[1]
    return (Test-Path (Join-Path $SP ("{0}-{1}.dist-info" -f $name, $ver)))
}
$todo = @($all | Where-Object { -not (Test-Installed $_.Name) })
if (($all.Count - $todo.Count) -gt 0) { Line ("[i] 有 {0} 个包已经装好，这次跳过" -f ($all.Count - $todo.Count)) }

$big  = @($todo | Where-Object { $_.Name -match '^(torch|torchaudio)-' })
$rest = @($todo | Where-Object { $_.Name -notmatch '^(torch|torchaudio)-' })
$qt   = @($rest | Where-Object { $_.Name -match '^(pyside6|shiboken6)-' })
$rest = @($rest | Where-Object { $_.Name -notmatch '^(pyside6|shiboken6)-' })

$groups = @()
for ($i = 0; $i -lt $WORKERS; $i++) { $groups += , @() }
$k = 0
foreach ($w in $rest) { $groups[$k % $WORKERS] += $w; $k++ }
if ($groups.Count -gt 0) { $groups[0] += $qt }   # Qt 那几件共用目录，必须同一条流水线

Line ''
Line ("[3/5] 并行装 {0} 个小件（{1} 路同时装，torch 留到最后）..." -f $rest.Count, $WORKERS)
$running = @()
for ($i = 0; $i -lt $groups.Count; $i++) {
    if ($groups[$i].Count -eq 0) { continue }
    $listFile = Join-Path $work ("g$i.txt")
    Write-ListFile $listFile ($groups[$i] | ForEach-Object { $_.FullName })
    $running += [pscustomobject]@{
        Idx  = $i
        N    = $groups[$i].Count
        Pkgs = $groups[$i]
        Proc = Start-Process -FilePath $PY -NoNewWindow -PassThru `
            -ArgumentList (@('-m', 'pip', 'install', '--no-index', '--no-deps', '--no-warn-script-location',
                             '--disable-pip-version-check', '-r', $listFile)) `
            -RedirectStandardOutput (Join-Path $work "g$i.out") -RedirectStandardError (Join-Path $work "g$i.err")
    }
}
Line ("      {0} 路已经跑起来，每路 {1} 个" -f $running.Count, (($running | ForEach-Object { $_.N }) -join '/'))

$t0 = Get-Date
while (@($running | Where-Object { -not $_.Proc.HasExited }).Count -gt 0) {
    $done = @(Get-ChildItem $SP -Filter '*.dist-info' -Directory -ErrorAction SilentlyContinue).Count
    Line ("      {0:hh\:mm\:ss}  已装 {1} 个包（还在装）" -f ((Get-Date) - $t0), $done)
    Start-Sleep -Seconds 3
}
foreach ($r in $running) { try { $r.Proc.WaitForExit() } catch { } }

# 逐条补装没落的
$failed = @()
$left = @($rest | Where-Object { -not (Test-Installed $_.Name) })
if ($left.Count -gt 0) {
    Line ("      {0} 个没落地，逐条补装 ..." -f $left.Count)
    foreach ($w in $left) {
        & $PY -m pip install --no-index --no-deps --no-warn-script-location --disable-pip-version-check $w.FullName *> $null
        if (-not (Test-Installed $w.Name)) { $failed += $w.Name }
    }
}
Line ("      小件装完，用时 {0:mm\:ss}" -f ((Get-Date) - $t0))

# torch 最后
foreach ($w in $big) {
    Line ''
    Line ("[4/5] 最后装大件：{0}（{1:N0} MB，解包要几分钟，别关窗口）" -f $w.Name, ($w.Length / 1MB))
    & $PY -m pip install --no-index --no-deps --no-warn-script-location --disable-pip-version-check $w.FullName
    if (-not (Test-Installed $w.Name)) { $failed += $w.Name }
}

# 源码包（encodec 这种只发 sdist 的）：--no-build-isolation 就地编译，不联网
foreach ($s in $sdists) {
    Line ''
    Line ("[i] 单独装源码包：{0}（就地编译，不联网）" -f $s.Name)
    & $PY -m pip install --no-index --no-deps --no-build-isolation --no-warn-script-location --disable-pip-version-check $s.FullName
    if ($LASTEXITCODE -ne 0) {
        & $PY -m pip install --no-index --no-deps --no-warn-script-location --disable-pip-version-check $s.FullName
        if ($LASTEXITCODE -ne 0) { $failed += $s.Name }
    }
}
Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue

# ---------- 6. 验收 ----------
Line ''
Line '[5/5] 验收 ...'
& $PY -c "import torch,numpy,torchaudio,transformers;print('torch',torch.__version__);print('numpy',numpy.__version__);print('torchaudio',torchaudio.__version__);print('transformers',transformers.__version__);print('CUDA:',torch.cuda.is_available());print('GPU:',torch.cuda.get_device_name(0) if torch.cuda.is_available() else '-')"
try { & $PY -c "import faster_whisper;print('faster-whisper ok')" } catch { Line '[!] faster-whisper 没装上，whisper 识别会不可用' }

Line ''
if ($failed.Count -gt 0) {
    Line ("[!] 有 {0} 个没装上（其余都好了，不影响主流程）：" -f $failed.Count)
    $failed | ForEach-Object { Line ("      - {0}" -f $_) }
    Line '    要补的话：面板里勾「全部依赖」联网装一次，或把这一行发给豆包。'
} else {
    Line '      全部装完，一个没漏。'
}
Line '    打开 MOCO →「环境与模型检测」→ 点「检测」，torch / 依赖那几行应该变成已装好；'
Line '    模型权重（F5-TTS、whisper）不在本包里，用面板「安装勾选」或网盘那份。'
