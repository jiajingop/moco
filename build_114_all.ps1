$ErrorActionPreference = "Continue"
$log = "E:\Comfy-Desktop\gongJu\desktop_pet\build_all114.log"
function Say($s) { "$(Get-Date -Format 'HH:mm:ss')  $s" | Add-Content -LiteralPath $log -Encoding utf8 }
Set-Location "E:\Comfy-Desktop\gongJu\desktop_pet"
$py = ".\.venv\Scripts\python.exe"
$iscc = "C:\Users\JIAJING\AppData\Local\Programs\Inno Setup 6\ISCC.exe"
Say "=== 1/6 目录版 PyInstaller ==="
Remove-Item -Recurse -Force dist_114, build_114 -ErrorAction SilentlyContinue
& $py -m PyInstaller MOCO_112.spec --noconfirm --distpath dist_114 --workpath build_114 > pyi114.log 2> pyi114.err.log
Say ("  目录版: " + (Test-Path dist_114\MOCOAI\MOCOAI.exe) + " 文件数 " + (Get-ChildItem dist_114\MOCOAI -Recurse -File).Count)

Say "=== 2/6 安装包 ISCC ==="
& $iscc /DMyOut=MOCOAI_v1.1.4 /DSrcDist=dist_114 installer\MOCO_1.1.2_final.iss > iscc114.log 2> iscc114.err.log
$setup = Get-Item dist_installer\MOCOAI_v1.1.4.exe
Say ("  安装包: {0:N2} MB" -f ($setup.Length/1MB))

Say "=== 3/6 单文件 ==="
Remove-Item -Recurse -Force dist_onefile114, build_one114 -ErrorAction SilentlyContinue
& $py -m PyInstaller MOCO_113_onefile.spec --noconfirm --distpath dist_onefile114 --workpath build_one114 > pyione114.log 2> pyione114.err.log
$one = Get-Item dist_onefile114\MOCOAI.exe
Say ("  单文件: {0:N2} MB" -f ($one.Length/1MB))

Say "=== 4/6 目录版 ZIP ==="
$pkg = "E:\Comfy-Desktop\gongJu\desktop_pet\_pkg114\MOCOAI"
Remove-Item -Recurse -Force (Split-Path $pkg) -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $pkg | Out-Null
Copy-Item -Recurse -Force "dist_114\MOCOAI\*" $pkg
Copy-Item -Force 使用说明.md,使用說明_繁體.md,README.md,README_EN.md,USER_GUIDE_EN.md,USER_GUIDE_JA.md,USER_GUIDE_KO.md,CHANGELOG.md,RELEASE_NOTES_1.1.4.md,资源占用说明.md $pkg
Copy-Item -Recurse -Force docs_assets $pkg
Copy-Item -Recurse -Force installer\runtime $pkg\runtime
$bat = "@echo off`r`ncd /d `"%~dp0`"`r`nstart `"`" `"MOCOAI.exe`"`r`n"
[IO.File]::WriteAllText((Join-Path $pkg '启动MOCO.bat'), $bat, [Text.Encoding]::Default)
$zipDir = "E:\Comfy-Desktop\gongJu\desktop_pet\dist_installer\MOCOAI_v1.1.4_目录版.zip"
Remove-Item -Force $zipDir -ErrorAction SilentlyContinue
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($pkg, $zipDir, [System.IO.Compression.CompressionLevel]::Optimal, $true)
Say ("  目录版 ZIP: {0:N1} MB" -f ((Get-Item $zipDir).Length/1MB))

Say "=== 5/6 源码 / 网页上传包 ==="
$src = "_srcclean114"
Remove-Item -Recurse -Force $src -ErrorAction SilentlyContinue
robocopy . $src /E /XD .venv __pycache__ models voices voice voice_out voice_samples voice_pack voice_local "保存" dist_112 dist_113 dist_114 dist_installer dist_onefile dist_onefile114 dist_test3 dist_exe build_112 build_113 build_114 build_one114 _pkg _pkg114 _版本存档 _srcclean114 release /XF config_girl.json .pet_girl.lock *.log > $null
Get-ChildItem $src -Directory | Where-Object { $_.Name -match '^(dist_|build_|wheels$)' } | Remove-Item -Recurse -Force
Get-ChildItem $src -File | Where-Object { $_.Name -match '\.(log|err|whl)$|^_bump|^_doc_|^thermo_cache|^config\.json$|^pet\.py\.before_name$|^DEBUG_LOG' } | Remove-Item -Force
& $py -c "import sys,os; sys.path.insert(0,r'installer'); import pack_zip as pz; src=r'_srcclean114'; out=r'dist_installer'; print(pz.check_sensitive(src) or '无'); pz.build(src,out,os.path.join(out,'MOCO-Desktop-Pet_v1.1.4_源码.zip'),True,False); pz.build(src,out,os.path.join(out,'MOCO_v1.1.4_网页上传版.zip'),False,False); pz.build(src,out,os.path.join(out,'MOCO_v1.1.4_网页上传版_英文名.zip'),False,True)" 2>&1 | ForEach-Object { Say ("  " + $_) }

Say "=== 6/6 归到 F:\moco ==="
$rel = "F:\moco\MOCO_v1.1.4_release"
New-Item -ItemType Directory -Force -Path $rel | Out-Null
Copy-Item -Force dist_installer\MOCOAI_v1.1.4.exe $rel
Copy-Item -Force dist_installer\MOCOAI_v1.1.4.exe "$rel\MOCOAI_v1.1.4_test.exe"
Copy-Item -Force dist_installer\MOCOAI_v1.1.4_目录版.zip $rel
Copy-Item -Force dist_onefile114\MOCOAI.exe "$rel\MOCOAI_v1.1.4_portable.exe"
Copy-Item -Force dist_installer\MOCO-Desktop-Pet_v1.1.4_源码.zip $rel
Copy-Item -Force dist_installer\MOCO_v1.1.4_网页上传版.zip $rel
Copy-Item -Force dist_installer\MOCO_v1.1.4_网页上传版_英文名.zip $rel
Copy-Item -Force 使用说明.md,使用說明_繁體.md,README.md,README_EN.md,USER_GUIDE_EN.md,USER_GUIDE_JA.md,USER_GUIDE_KO.md,CHANGELOG.md,RELEASE_NOTES_1.1.4.md,资源占用说明.md $rel
Get-ChildItem $rel | Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,2)}} | ForEach-Object { Say ("  " + $_.Name + "  " + $_.MB + " MB") }
Say "=== 全部完成 ==="
