# MOCO 桌宠 v1.1.3 发布说明（2026-12-16）

> **发布位置**：这一版发在 `1.1.3` 这个 Release 目录里（原 `1.1.1` 目录已改名成 `1.1.3`），标题 `MOCO_v1.1.3`，附件是 1.1.3 的文件。从 1.1.4 起改成每版独立 tag。
> 当时的做法是把所有包堆在一个目录；现在改为 tag＝版本号，历史 `1.1.3` 目录留作老版本兜底（`UPDATE_FOLDER_LOCK = "1.1.3"`）。
> **安装包必须命名为 `MOCOAI_v1.1.3.exe`**（不带 `_setup`），否则更新器找不到。

## 一、默认背景墙换成绿色代码幕墙

- 出厂开机画面就是**人物身后那片滚动的绿字**（`wall_theme` 为空 + `code_rain = True`），不再默认流星。
- 老用户升级后自动迁一次（配置里多一个 `wall_ver`）：启动时把背景墙清空、绿码墙打开，写回 `config_girl.json`，不用手动点。
- 其他背景墙保持原样，只是不再默认：右键菜单「背景墙」最前面多了 `绿码幕墙` 一格，后面才是雪花 / 梅花 / 樱花 / 银杏 / 炉火 / 孔明灯 / 萤火 / 流星 / 雾凇 / 细雨。转到哪格用哪格，转到「不用背景墙」全收。

## 二、三种交付形态（都在下面的附件里）

| 附件 | 大小 | 说明 |
|---|---|---|
| `MOCOAI_v1.1.3.exe` | 95.4 MB | 安装程序（**文件名就是更新器要的那个**）：一路下一步，建快捷方式，装完 1192 文件 / 241.4 MB，卸载零残留 |
| `MOCOAI_v1.1.3_目录版.zip` | 122 MB | 免安装：解压出 `MOCOAI\` 文件夹，双击 `启动MOCO.bat` 即跑，不写注册表 |
| `MOCOAI_v1.1.3_portable.exe` | 109 MB | 单文件：只有 exe，拷 U 盘就走；首次启动自解压慢 5~10 秒，语音克隆 / 屏幕 OCR 等大件不在里面 |
| `MOCO-Desktop-Pet_v1.1.3_源码.zip` | 34.3 MB | 源码包：`pet.py` + `env_check.py` + `dl_whl.py` + 16 个形象立绘 + 官方语音包 + 打包脚本 + **五语言手册** |
| `MOCO_v1.1.3_网页上传版.zip` | 34.3 MB | 网页上传用（语音包折成 `voice_offline.zip`） |
| `MOCO_v1.1.3_离线依赖包.zip` | 3.25 GB | **超过 GitHub 单文件 2 GB 限制，不放附件，走网盘**（夸克） |

三种形态代码完全一样，只是打包方式不同；exe 属性里文件版本 `1.1.3.0`，菜单底部显示 `版本 v1.1.3`。

## 三、依赖安装：torch 终于不卡了（本版重点）

以前的坑：面板点「一键装运行库」，实际跑的是 `pip install --force-reinstall torch==2.11.0+cu128`，pip 从 `download.pytorch.org` 单连接拉 2.6 GB，实测只有 **0.19 MB/s**（要 3.8 小时），界面上只停在一行 `Downloading torch… (2753.2 MB)`，看着就是「没反应」。

现在：

- **先探速再挑源**：上交镜像 / 阿里镜像 / 清华镜像 / 官方源 / 官方 R2 五路各拉前 2 MB 测速，按快慢排队，逐个试。
- **16 线程分段下载**（新增 `dl_whl.py`）：本地实测上交镜像 **15.0 MB/s**，2.6 GB 约 3 分钟；断点续传，杀进程重跑接着下；连续 90 秒没进展自动换下一个源。
- **装过就跳过**：检测到 CUDA 版 torch 就绪直接跳过，不再每次重下 2.6 GB。
- **顺序重排**：`① 便携 Python + pip` 先单独装 → 其余小件最多 **3 路并行**（pip 之间加锁排队，避免写同一个 site-packages；权重下载互不阻塞）→ **torch / torchaudio 最后单独装**。
- 「停止」现在能一次掐掉所有并行命令。

### 离线依赖包（断网也能装）

把 `MOCO_v1.1.3_离线依赖包.zip` 解压到程序目录（文件夹叫 `yilai` 或 `moco_offline` 都认），双击 `install_deps.bat`：

- 自动找程序：运行中的 `MOCOAI.exe` → 注册表 → `D:\MOCOAI` 等常见目录，找到了先停掉占文件的进程；
- 对着 `wheels_manifest.txt`（189 条）查缺，缺的**多路并行下载**（四个镜像轮换）；
- 小件**多路并行安装**，**torch / torchaudio 最后单独装**；
- 已装过的包自动跳过，重跑不重装；`set MOCO_WORKERS=8` 可加并行路数，`set MOCO_APP_DIR=...` 可指定目录。

包内 189 个 wheel（含 pip / setuptools 用来给空引擎引导 pip），干净引擎实测：小件 184 个并行 **45 秒**装完 → torch 解包几分钟 → 验收 `torch 2.11.0+cu128 / numpy 1.26.4 / torchaudio 2.11.0+cu128 / CUDA True / faster-whisper ok`，一个包没漏。

## 四、修复

- **自动更新目录锁死 `1.1.1`**（1.1.4 起已改为「每版一个 tag，tag 名＝版本号」，`1.1.3` 目录留作兜底）：`update_exe_url()` 的 tag 默认值改成 `UPDATE_FOLDER_LOCK`；`probe_release()` / `release_asset()` 先问 `releases/tags/<版本>`，拿不到自动回落 `releases/tags/1.1.1` 并按名字里的 `v<版本>` 挑 exe。这样以后每个新版本只往 1.1.1 那个目录里堆文件，不用新建 tag，更新也不会 404。
- **菜单版本号**：`APP_VERSION` 由 `1.1.2` 改成 `1.1.3`，菜单、更新检查、exe 文件版本三处统一。
- **离线装一个包就整体崩**：`requirements.txt` 钉 `antlr4-python3-runtime==4.9.3` 而包里是 4.13.2，`pip install -r` 整体事务失败。现在不再按清单钉版本，直接把 `wheels\*.whl` 实际文件递给 pip；`transformers-stream-generator` 注释掉（PyPI 无 wheel）。
- **便携 Python 没 pip**：包里补 `pip` / `setuptools` / `wheel` 三个轮子，脚本先把 `Lib\site-packages` 补进 `python310._pth`，再用 `python -m zipfile -e` 就地解出 pip，然后才开始装。
- **`encodec` 只有源码包**：改用 `--no-build-isolation` 就地编译，不再离线必失败。
- 卸载会清 `icon_girl.ico` / `icon_girl.png` / `splash.png` / `docs_assets` 这些运行时生成的残留。

## 五、资源占用

断开本地模型和云模型后，后台占用几乎可以不计：CPU 0.6%、内存 646.8 MB（两个实例）、磁盘 0 MB/s、网络 0 Mbps、显存 0。详见 `资源占用说明.md`（含 `docs_assets\` 两张实测截图）。

## 六、已知限制

- 离线包与安装包都不含模型权重（F5-TTS 约 1.3 GB、whisper 约 460 MB、Qwen / DeepSeek 各约 3 GB），权重在面板「安装勾选」里下载或走网盘。
- 单文件版为了压到 109 MB，剔除了 torch / faster-whisper / cv2 / librosa，声音克隆、屏幕 OCR、音高分析不可用；要用这些请装安装包或目录版再补依赖。
- 便携 Python 是 3.10 版，只有 `cp310` 的 wheel 能用。
- 源码同步：本机 `git push` 过不了凭据弹窗，`1.1.3` 的提交在本地仓库（最新 `d087d4b`），推上去之后 GitHub 的 "Download ZIP" 就与源码包一致。
