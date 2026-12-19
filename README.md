# MOCO 桌面萌宠（v1.1.6）

<img src="MOCO_logo.png" width="96" align="right" alt="MOCO">

[中文](README.md) · [English](README_EN.md) · [完整使用手册](使用说明.md) · [繁體中文](使用說明_繁體.md) · [日本語](USER_GUIDE_JA.md) · [한국어](USER_GUIDE_KO.md) · [更新日志](CHANGELOG.md) · [版本说明](RELEASE_NOTES_1.1.6.md) · [繁體](RELEASE_NOTES_1.1.6_繁體.md) · [EN](RELEASE_NOTES_1.1.6_EN.md) · [日本語](RELEASE_NOTES_1.1.6_JA.md) · [한국어](RELEASE_NOTES_1.1.6_KO.md)

一只会敲键盘的白发小女娃，坐在 Windows 桌面角陪你干活：你打字，她双手跟着敲；你说话，她听得懂、会回答；她的嘴能对齐你给的立绘，声音可以是你的。

全部在本机跑（云端大模型为可选项），除了 edge-tts 在线音色和天气需要联网，其它都能离线。

> **只想用、不想配环境？** 下 `MOCOAI_v1.1.6.exe`（170.7 MB），双击一路下一步；装完约 327 MB / 1470 个文件，自带便携 Python，系统不用装 Python。
>
> 下载页两个，内容一样，在哪边看就在哪边下：
> - **Gitee**（[Releases](https://gitee.com/mocoai/moco/releases)）—— 附件受单文件 100 MB 限制，发布件拆成 **14 个 90 MB 分卷**；下齐同一个发布件的 `.part*` 到同一个文件夹，双击 `合并还原.bat` 拼回整包
> - **GitHub**（[Releases](https://github.com/jiajingop/moco/releases)）—— 整包单文件，下完直接用
>
> **想改代码？** 往下看「快速开始」。

---

## 功能

- **耗能**：空闲约 5% CPU、约 180 MB 内存，不占显存；只有切到本地模型聊天时才吃约 1.5 GB 显存。
- **出厂默认**：形象＝白发少女（`桌宠_03_少女`）、菜单＝暮光皮肤 47%、背景＝**绿色代码幕墙**、三盏灯（本地／OLLAMA／联网）全关、云端 KEY 为空。
- **立绘桌宠**：任意 PNG 拖到人物身上即可换上。程序自动去背、找嘴、找键盘四角，双手落在你自己的键盘上。
- **木纹桌面 + 鼠标垫**（v1.1.6 新）：人物手底下铺一块实木桌面，材质 / 图案 / 旋转 / 不透明度 / 纹路方向 / 大小 / 位置都能调；桌面上摆一块鼠标垫，画面里那只鼠标跟着真光标走、点击泛涟漪，手也跟着抬一下。
- **键盘编辑进菜单**（v1.1.6 新）：「键盘和鼠标 › 键盘编辑」直接调中心 X/Y、旋转、大小、拉伸、斜切、微调，拖完点「生成图片」就落盘。
- **显示小图标总开关**（v1.1.6 新）：气泡、锁、联网 / 本地、G-V-M 占用条、温度计一条开关全收 / 全放。
- **口型对齐**：麦克风音量或 TTS 音频驱动嘴型；支持「闭嘴 + 张口」两张图。
- **打字联动**：真实键盘事件驱动双手敲键、头顶飘字、字母从键帽冒出；敲键声五种可选。
- **语音对话**：edge-tts 十六个在线音色（简中 5 / 繁體 3 / 英 4 / 日 2 / 韩 2，默认按每句话的语言自动选） → faster-whisper 本地识别 → 本地 ollama / 自带 `ai_brain.py` / 云端 OpenAI 兼容接口，任选。
- **声音克隆**：F5-TTS。现场录 12 秒，或拿现成录音复制音色；本地服务跑在 `11435`。
- **断网也有声**：本地语音包 → 本机克隆引擎 → Windows 本机语音，三级兜底。
- **AI剪切板**：「AI 对话」里一条切两半——左半边总闸（**默认关**，关着剪贴板一个字都不读，翻译 / 划词 / 念出来全停），存下来的原文和译文在程序目录的 `AI剪切板\` 里。
- **聊天助手**：一级菜单里一条切两半——左半边开关（**默认关**，关着完全不碰你的聊天窗口），右半边 `设置 ▸`（关着进不去，一关里面功能也全关）。开着才盯微信 / QQ 窗口，来新消息先拟一句问你要不要发。
- **环境自检**：一屏看清缺哪个包、模型下到哪、torch 是不是 CUDA 版。
- **五语言界面**：中文 / 繁體中文 / English / 日本語 / 한국어。右键「语言 Language」一行直接切，切完不用重启。
- **右键菜单是浮在桌面上的卡片**：没有整片底板，一条条圆角小卡片飘在壁纸上；名字条钉在最上面，点一下就在菜单里改名。
- **名字下面那张图是造型切换器**：一排五张，中间最大（现在这个），点旁边就换；图上滚滚轮看特写。
- **聊天窗从头顶气泡里长出来**：点图标或按 **小键盘 `.`** 都行，底栏带一颗「联网」三态小开关。
- **在线更新**：版本条自己嗅 GitHub —— 红点＝无更新，绿点＝服务器上真有这个包（点一下直达下载）。

---

## 下载

成品都在 **Releases** 页里（每个版本一个 tag，tag 名＝版本号）。两个站都有，在哪边看就在哪边下：

- **Gitee** —— [releases/tag/1.1.6](https://gitee.com/mocoai/moco/releases/tag/1.1.6)：附件单文件上限 100 MB，发布件按 90 MB 切成 **14 个分卷**（`MOCOAI_v1.1.6.exe.part01`、`.part02` …）。把同一个发布件的所有 `.part*` 下到**同一个文件夹**（文件名别改），双击同目录的 `合并还原.bat` 就拼回原始文件，再用 `SHA256SUMS.txt` 核对。
- **GitHub** —— [releases/tag/1.1.6](https://github.com/jiajingop/moco/releases/tag/1.1.6)：附件是整包单文件，下完直接用，不用合并。

| 文件 | 体积 | 怎么用 |
|---|---|---|
| `MOCOAI_v1.1.6.exe` | 170.7 MB | **推荐**。安装程序：一路下一步，建快捷方式，卸载零残留 |
| `MOCOAI_v1.1.6_目录版.zip` | 189.3 MB | 免安装目录版：解压出 `MOCOAI\`，双击 `启动MOCO.bat` 就跑，不写注册表 |
| `MOCOAI_v1.1.6_portable.exe` | 186.9 MB | 单文件版：拷 U 盘就走；首次启动要解包，慢 20~30 秒 |
| `MOCOAI_v1.1.6_网页上传版.zip` | 170.7 MB | 安装包压成 zip，给不收 `.exe` 的渠道 |
| `MOCO-Desktop-Pet_v1.1.6_源码.zip` | 142.0 MB | 源码包，含五语言手册 |
| `MOCO_v1.1.5_离线依赖包.zip` | 3.25 GB | 189 个 wheel + 脚本：断网也能把 torch / PySide6 / faster-whisper 装齐；**超过 GitHub 单文件 2 GB 限制，走网盘** |

校验：`certutil -hashfile MOCOAI_v1.1.6.exe SHA256`，对照 `SHA256SUMS.txt`。

> **发布位置**：从 1.1.5 起每个版本一个 tag，tag 名＝版本号，附件里放 `MOCOAI_v<版本>.exe` 与 `MOCOAI_v<版本>_test.exe`。历史目录 `1.1.3`（内含 1.1.0 / 1.1.1 / 1.1.3 三个旧包）**别删、别再改名**——老版本直链还靠它。程序先问 `releases/tags/<版本>`，问不到才回落 `UPDATE_FOLDER_LOCK = "1.1.3"`。

**依赖装不上怎么办**：把离线依赖包解压到程序目录（文件夹叫 `yilai` 或 `moco_offline` 都认），双击 `一键安装依赖.bat`：它会自动找 MOCO 装在哪儿、停掉占文件的进程，对着 `wheels_manifest.txt` 查缺 → **多路并行下载 + 多路并行安装** → **torch / torchaudio 最后单独装**；装过的自动跳过，重跑不重装。

**离线语音包（断网也能出声）**：16 个官方音色（简中 5 / 繁體 3 / 英 4 / 日 2 / 韩 2）+ 本地克隆参考，共 165 个文件 / 5.5 MB。

- 用安装包的：`runtime` 和语音包已随包装好，断网直接出声。
- 下源码的：语音包折成 `voice_offline.zip`，解压到程序目录（和 `pet.py` 同级，得到 `voice_pack\` 与 `voice_local\`）即可；不装也能跑，只是走系统 TTS。
- 自己造包：`python gen_voice_pack.py`，`voice_pack\index.json` 是索引。

---

## 环境要求

| 项 | 要求 |
|---|---|
| 系统 | Windows 10 / 11 x64 |
| Python | 3.10 或 3.11（3.12+ 上 torch / F5-TTS 轮子不全） |
| 显卡 | 可选。有 NVIDIA 卡时声音克隆和本地大模型快很多；纯 CPU 也能跑，只是慢 |

---

## 快速开始

```bat
git clone https://github.com/jiajingop/moco.git
cd moco

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python pet.py --slot girl --pos right
```

或者直接用仓库根目录的三个批处理（推荐新手）：

| 文件 | 用途 |
|---|---|
| `1_一键安装.bat` | 建 `.venv` + 装依赖，可选装本地大模型 / 声音克隆；已装过会跳过，可反复跑 |
| `2_启动桌宠.bat` | 启动桌宠（等价 `pet.py --slot girl --pos right`） |
| `3_编辑工具.bat` | 数字菜单：键盘摆放 / 飘字位置、鼠标摆放、手臂手指、左右手、生成发亮字母、重新抠图 |

启动后**右键人物或托盘图标**打开菜单；日志在 `%TEMP%\pet_ask.log`。

### 换上你自己的立绘

仓库里**不含任何角色立绘**，第一次启动看到的是内置的矢量占位小圆头——这是正常的。

把图拖到人物身上就行。出图建议：

> 竖版、PNG、Q 版三头身、坐在小木凳上、前面小书桌放白色键盘、双手轻搭键盘、背景纯色或透明、画面里只有一个人。

最好一次给两张：一张闭嘴、一张微张口——第一张当闭嘴、第二张当张嘴，口型准很多。程序会自动去背、量嘴的位置、找键盘四角，存进 `assets_lib/<图片名>/`，之后点名字下面那排图就能切回来。

---

## 可选组件

### 1. 声音克隆（F5-TTS）

```bat
:: 有 NVIDIA 卡（CUDA 12.8）
pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128

pip install -r requirements-tts.txt

:: 国内网络慢的话
set HF_ENDPOINT=https://hf-mirror.com

python clone_tts.py --serve --port 11435
```

首次启动会自动下 `F5TTS_v1_Base` 权重（约 1.3 GB）到
`%USERPROFILE%\.cache\huggingface\hub\models--SWivid--F5-TTS`。

### 2. 语音识别 / 读屏 OCR

```bat
pip install -r requirements-ai.txt
```

whisper 模型（tiny / base / small）第一次用时自动下。

### 3. 本地大模型

装 [ollama](https://ollama.com/)，然后：

```bat
ollama pull qwen2.5:1.5b
```

桌宠默认连 `http://127.0.0.1:11434`。不想装 ollama，也可以让它自带的 `ai_brain.py` 跑（把任意 OpenAI 兼容接口代理到 11434）。

云端大脑在「AI 对话 → 连接与设置」里填 Key，支持智谱 GLM、硅基流动等 OpenAI 兼容服务。**没填 Key 时固定走本地**，不会“看着是云端、一打字就报错”。

---

## 目录结构

```
MOCO-Desktop-Pet/
├─ pet.py               主程序（窗口 / 口型 / 打字联动 / 菜单 / 对话）
├─ env_check.py         环境与模型检测面板（含多源测速 + 16 线程下载）
├─ dl_whl.py            大件 wheel 分段下载器（断点续传 / 90 秒卡死保护）
├─ typing_watch.py      读前台输入框，飘你真正打出来的字
├─ clone_tts.py         F5-TTS 克隆服务（11435）
├─ ai_brain.py          OpenAI 兼容小代理（11434）
├─ chat_helper.py       聊天助手（微信/QQ 读屏）
├─ download_model.py    模型下载
├─ gen_voice_pack.py    离线语音包生成
├─ voice_pack/          离线语音包（5 套官方音色）
├─ voice_local/         本地克隆语音参考（ref.wav + ref.txt）
├─ assets_lib/          拖进来的形象，一个形象一个文件夹
├─ assets_shared/       共用素材（木纹桌面、鼠标垫、鼠标）
├─ 键盘鼠标动作/         手指 / 手臂 / 鼠标的逐键动作帧
├─ tools_legacy/        历史一次性脚本（归档，可无视）
├─ installer/           PyInstaller spec / Inno Setup 脚本 / 打包工具
├─ config.example.json  配置模板
├─ 1_一键安装.bat        建 .venv + 装依赖（可选大模型 / 声音克隆）
├─ 2_启动桌宠.bat        启动，等价 pet.py --slot girl --pos right
├─ 3_编辑工具.bat        数字菜单：键盘摆放 / 鼠标摆放 / 手臂手指 / 抠图…
├─ 使用说明.md          完整手册（简体中文）
├─ 使用說明_繁體.md     完整手册（繁體中文）
├─ USER_GUIDE_EN.md     完整手册（English）
├─ USER_GUIDE_JA.md     取扱説明書（日本語）
├─ USER_GUIDE_KO.md     사용 안내서（한국어）
├─ README.md / README_EN.md
├─ RELEASE_NOTES_1.1.6.md / _繁體 / _EN / _JA / _KO
└─ CHANGELOG.md         版本日志
```

运行时会生成：`config_girl.json`（本机配置，**含 Key，别提交**）、`voice_samples/`、`voices/`、`voice_out/`。

---

## 配置

```bat
copy config.example.json config_girl.json
```

常用项（完整说明见 `使用说明.md` 第八节）：

| 键 | 说明 |
|---|---|
| `voice` | 当前音色（`zh-CN-XiaoxiaoNeural` 之类，或克隆音色名） |
| `ai_mode` | `local` / `cloud` |
| `ai_cloud_key` / `ai_cloud_model` | 云端大脑的 Key 与模型名 |
| `ollama_model` | ollama 里的模型名，默认 `qwen2.5:1.5b` |
| `wall_theme` | 背景墙，空＝绿色代码幕墙 |
| `usage_on` | 右侧占用条（`false` 关掉，省得每 2 秒问一次 `nvidia-smi`） |
| `lang` | 界面语言 `zh` / `hant` / `en` / `ja` / `ko` |
| `preload_local` | 启动时是否预热本地模型，默认 `false` |

---

## 常见问题

**双击没反应 / 停在启动界面**
看 `%TEMP%\pet_ask.log` 和 `%TEMP%\pet_crash.log`；装的是安装包的话，用程序目录里的 `启动MOCO.bat` 跑一遍看控制台。

**面板装依赖卡在 torch**
torch 2.6 GB，以前单连接只有 0.19 MB/s，看着就是“没反应”。v1.1.5 改成五源测速 + 16 线程分片 + 90 秒无进展自动换源，实测 15 MB/s。实在不行就用离线依赖包。

**在别的窗口打字就崩**
确认配置里 `ime_letters` 是 `false`。为 `true` 时会跨进程读输入框的 UIA 树，部分软件下会原生崩溃，所以默认关。

**`ResolutionImpossible`**
`opencv-python` 新版要 `numpy>=2`，`f5-tts` 在 3.10 下要 `numpy<=1.26.4`。声音克隆那条链里不要装 opencv，或固定 `numpy==1.26.4`。

**端口被占**
`11434`（本地大脑 / ollama）、`11435`（声音克隆）被占时，关掉占用进程或改端口。

**一台电脑能开两个吗**
不能。单例锁 + 窗口标题双重判断；想强开加 `--allow-dup`。

---

## 命令行参数

```bat
python pet.py [--slot girl|boy] [--pos left|right] [--allow-dup] [--preview 图片路径]
```

`--preview` 只做渲染预览，不开窗、不连服务，适合调试形象与嘴位。

---

## 打包（自己重打安装包）

```bat
:: 1. 目录版
.venv\Scripts\python.exe -m PyInstaller MOCO_112.spec --noconfirm --distpath dist_113 --workpath build_113

:: 2. 安装包（Inno Setup 6；/DMyOut 决定文件名，发布时必须叫 MOCOAI_v1.1.6）
ISCC.exe /DMyOut=MOCOAI_v1.1.6 installer\MOCO_1.1.2_final.iss

:: 3. 单文件版
.venv\Scripts\python.exe -m PyInstaller MOCO_113_onefile.spec --noconfirm --distpath dist_onefile
```

版本号三处要对齐：`pet.py` 的 `APP_VERSION`、`installer\version_info.txt`、iss 里的 `MyVer`。

---

## 许可证

MIT，见 [LICENSE](LICENSE)。

用到的第三方项目与协议：

- [F5-TTS](https://github.com/SWivid/F5-TTS)（MIT）——声音克隆
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)（MIT）——语音识别
- [edge-tts](https://github.com/rany2/edge-tts)（GPL-3.0）——在线音色
- [Qt for Python / PySide6](https://doc.qt.io/qtforpython/)（LGPL-3.0）
- [ollama](https://github.com/ollama/ollama)（MIT）——本地大模型

仓库不含任何模型权重；角色立绘只留目录说明。**离线语音包随仓库**（`voice_pack/`、`voice_local/`，网页上传版为 `voice_offline.zip`），断网也能出声。

---

## 说明

这个项目是从一台笔记本上的自用桌宠慢慢长出来的，代码风格以“能跑、好改”为主。欢迎提 issue 或 PR：换形象、加动作、接别的 TTS 都行。
