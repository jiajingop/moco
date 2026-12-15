# MOCO 桌面萌宠（v1.1.3）

<img src="icon_girl.png" width="88" align="right" alt="MOCO">

[中文](README.md) · [English](README_EN.md) · [繁體中文](USER_GUIDE_zh-Hant.md) · [日本語](USER_GUIDE_JA.md) · [한국어](USER_GUIDE_KO.md) · [完整使用手册](USER_GUIDE_zh.md) · [Full guide (EN)](USER_GUIDE_EN.md) · [更新日志](CHANGELOG.md)

一只会敲键盘的白发小女娃，坐在 Windows 桌面角落陪你干活：你打字，她双手跟着敲；你说话，她听得懂、会回答；她的嘴能对齐你给的立绘，声音可以是你的。

全部在本机跑（云端大模型为可选项），除了 edge-tts 在线音色需要联网，其它都能离线。

> **只想用、不想配环境？** 直接下载 **[MOCOAI_v1.1.3_setup.exe（约 95 MB）](https://github.com/jiajingop/moco/releases/download/1.1.3/MOCOAI_v1.1.3_setup.exe)**，双击一路下一步即可；装完约 240.6 MB，自带便携 Python，不用系统装 Python；老版本都在 [Releases](https://github.com/jiajingop/moco/releases)。
> **想改代码？** 往下看「快速开始」，用源码跑。

---

## 功能

- **耗能**：空闲约 5% CPU、约 180 MB 内存，不占显存；只有切到本地模型聊天时才会用到约 1.5 GB 显存（详见 `USER_GUIDE_zh.md` 第 0.1 节）。
- **默认值**：形象＝白发少女（桌宠_03_少女）、菜单＝暮光 + 流星墙、三盏灯（本地模型 / ollama / 联网）全关、云端 KEY 为空；5 个官方音色随程序自带，断网时走本地语音包 → 本机克隆 → Windows 本机语音三级兜底。
- **立绘桌宠**：任意 PNG 拖到人物身上即可换上。程序自动抠底、找嘴、找键盘四角，双手会落在你自己的键盘上。
- **口型对齐**：麦克风音量或 TTS 音频驱动嘴型；支持「闭嘴 + 张口」两张图，口型更准。
- **打字联动**：真实键盘事件驱动双手敲键、头顶飘字、字母从键帽冒出；敲键声可选五种音色。
- **语音对话**：edge-tts 五个在线音色 → faster-whisper 本地识别 → 本地 ollama / 自带 `ai_brain.py` / 云端 OpenAI 兼容接口，任选。
- **声音克隆**：F5-TTS。现场录 12 秒，或拿一段现成录音复制音色；本地服务跑在 `11435`。
- **聊天助手**：盯微信 / QQ 窗口，来新消息先拟一句（默认先问你，不自动发）。
- **环境自检**：一屏看清缺哪个包、模型下到哪、torch 是不是 CUDA 版。
- **五语言界面**：中文 / 繁體中文 / English / 日本語 / 한국어。右键一级菜单「语言 Language」直接切，默认中文，切完不用重启，下次右键就是新语言（一级、二级菜单与托盘提示一起变）。
- **右键菜单是浮在桌面上的卡片**：没有整片底板，一条条圆角小卡片飘在壁纸上，行间 5px；按住「她的图」中间或空白能把整张菜单拖着走，松手 0.2 秒滑回原位；名字条钉在最上面，点一下就在菜单里改名。
- **名字下面那张图是造型切换器**：一排五张——中间最大（现在的造型），左右各六成、最外各三成；点旁边的小图就换成它（形象库绕着转，桌面上的小人当场跟着换），图上滚滚轮放大缩小看特写。
- **聊天窗从头顶气泡里长出来**：点图标 / 按 **小键盘 `.`** 都会从图标那一小点放大成窗（再按一下 `.` 就缩回图标里）；底栏带一颗「联网」小开关（断网 / 再点一下 / 联网三态，跟菜单里那颗同步）。
- **在线更新**：版本条会自己嗅 GitHub 上的新版本号——红点=无更新，绿点=服务器上真有这个包（点一下直达下载页），人物头上还会冒一颗跳动的金黄 ▲ 提醒。

---

## 环境要求

| 项 | 要求 |
|---|---|
| 系统 | Windows 10 / 11 x64 |
| Python | 3.10 或 3.11（3.12+ 上 torch / f5-tts 轮子不全） |
| 显卡 | 可选。有 NVIDIA 卡时声音克隆和本地大模型快很多；纯 CPU 也能跑，只是慢 |

---

## 直接下载安装包

不想自己配 Python 环境的话，直接用打包好的安装程序：

| 文件 | 大小 | 说明 |
|---|---|---|
| [MOCOAI_v1.1.3_setup.exe](https://github.com/jiajingop/moco/releases/download/1.1.3/MOCOAI_v1.1.3_setup.exe) | 约 128 MB | 双击 → 一路下一步 → 桌面出现 MOCO 图标（装完约 275.9 MB，1423 个文件） |
| MOCOAI_v1.1.3_目录版.zip | 155 MB | 免安装版：解压得到 `MOCOAI\` 文件夹，双击 `启动MOCO.bat` 或 `MOCOAI.exe` 就跑，不写注册表 |
| MOCOAI_v1.1.3_portable.exe | 109 MB | 单文件版：只有 exe，双击即跑；首次启动自解压慢 5~10 秒，语音克隆/屏幕 OCR 等大件功能不在里面 |
| MOCO_v1.1.3_离线依赖包.zip | 3.25 GB | 189 个 wheel + 安装脚本：断网也能把 torch / PySide6 / faster-whisper 装齐（多路并行，torch 最后装） |

> 安装包 128 MB 超过 GitHub 网页上传单文件 25 MB 的限制，所以放在 **Releases** 附件里，不进仓库本体。版本说明见 [RELEASE_NOTES_1.1.3.md](RELEASE_NOTES_1.1.3.md)，本次调试与故障修复细节见 [DEBUG_LOG_2026-12-15.md](DEBUG_LOG_2026-12-15.md)。

**依赖装不上怎么办**：安装目录版 / 目录版都可以把离线依赖包解压到程序目录下（叫 `yilai` 或 `moco_offline` 都认），再双击 `install_deps.bat`，它会自动找 MOCO 装在哪儿、停掉占文件的进程，然后**多路并行下载 + 多路并行安装**，`torch` / `torchaudio` 留到最后单独装；已经装好的包自动跳过，重跑不重装。

**离线语音包（断网也能出声）**：官方音色 5 套 + 本地克隆参考，共 165 个文件 / 5.5 MB。

- 用安装包的：`runtime` 和语音包已随包装好，断网直接能出声，什么都不用做。
- 下载仓库源码的：语音包折成了一个 `voice_offline.zip`，解压到程序目录（和 `pet.py` 同级，得到 `voice_pack\` 与 `voice_local\`）即可离线发音；不装也能跑，只是没声、走系统 TTS。
- 自己造包：`python gen_voice_pack.py` 现生成，`voice_pack\index.json` 是索引。

安装包和源码是同一份代码，只是把 Python 运行时和依赖一起封进去了：

- 装完**不会自动启动**，双击桌面图标才开
- 第一次启动约 1 秒出画面
- 模型权重不在包里，第一次用右键 →「环境与模型 → 环境与模型检测」按需勾选下载
- 安装目录里带五份 Markdown 手册（简体中文 / 繁體中文 / English / 日本語 / 한국어）和 `打开日志.bat`

> 改过代码想重新打包：`installer/version_info.txt` + `installer/佳佳桌宠.iss`，PyInstaller → Inno Setup 两步，成品自动落到 `installer/` 里配置的输出目录。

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

或者建好 `.venv` 后直接双击 `run.bat`。

启动后**右键人物或托盘图标**打开菜单。第一次启动约 1 秒出画面，日志在 `%TEMP%\pet_ask.log`。

### 换上你自己的立绘

仓库里**不含任何角色立绘**（`assets_girl/` 是空目录），第一次启动看到的是程序内置的矢量占位小圆头——这是正常的。

把你的图拖到人物身上就行。出图建议：

> 竖版、PNG、Q 版三头身、坐在小木凳上、前面小书桌放白色键盘、双手轻搭键盘、背景纯色或透明、画面里只有一个人。

最好一次给两张：一张闭嘴、一张微张口——拖进去时第一张当闭嘴、第二张当张嘴，口型会准很多。程序会自动去背、量嘴的位置、找键盘四角，存进 `assets_lib/<图片名>/`，之后右键名字下面那排五张图，点一下就切回来。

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

首次启动会自动下 `F5TTS_v1_Base` 权重（约 1.3GB）到
`%USERPROFILE%\.cache\huggingface\hub\models--SWivid--F5-TTS`。

桌宠会自动连 `11435`；菜单「声音与口型 → 声音」里能看到引擎状态，点「现场录一段」造第一个音色。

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

桌宠默认连 `http://127.0.0.1:11434`。不想装 ollama，也可以用它自带的 `ai_brain.py`（把任意 OpenAI 兼容接口代理到 11434）。

云端大脑在「AI 对话 → 大脑选哪个 → 云端大模型」里填 Key，支持智谱 GLM、硅基流动等 OpenAI 兼容服务。**没填 Key 时固定走本地**，不会出现"看着是云端、一打字就报错"。

---

## 目录结构

```
MOCO-Desktop-Pet/
├─ pet.py               主程序（窗口 / 口型 / 打字联动 / 菜单 / 对话）
├─ env_check.py         环境与模型检测面板
├─ typing_watch.py      读前台输入框，飘你真正打出来的字
├─ aud_mute.py          录音时静音系统
├─ clone_tts.py         F5-TTS 克隆服务（11435）
├─ asr_once.py          一次性语音识别
├─ ai_brain.py          OpenAI 兼容小代理（11434）
├─ chat_helper.py       聊天助手（微信/QQ 读屏）
├─ download_model.py    模型下载
├─ gen_voice_pack.py    离线语音包生成
├─ voice_pack/          离线语音包（5 套官方音色，index.json + mp3）<br>网页上传版里折成 voice_offline.zip
├─ voice_local/         本地克隆语音参考（ref.wav + ref.txt）
├─ assets_girl/         默认形象目录（放 character.png / mouth_open.png）
├─ assets_lib/          拖进来的形象，一个形象一个文件夹
├─ installer/           PyInstaller 版本资源、md → html 转换
├─ config.example.json  配置模板
├─ USER_GUIDE_zh.md          完整使用手册（简体中文）
├─ USER_GUIDE_zh-Hant.md     完整使用手册（繁體中文）
├─ USER_GUIDE_EN.md     完整使用手册（英文版）
├─ USER_GUIDE_JA.md     取扱説明書（日本語）
├─ USER_GUIDE_KO.md     사용 안내서（한국어）
├─ README.md / README_EN.md
├─ RELEASE_NOTES_EN.md  v1.0 release notes (English)
└─ CHANGELOG.md         版本日志
```

运行时会生成：`config_girl.json`（本机配置，**含 Key，别提交**）、`voice_samples/`、`voices/`、`voice_out/`。

---

## 配置

```bat
copy config.example.json config_girl.json
```

常用项：

| 键 | 说明 |
|---|---|
| `voice` | 当前音色（`zh-CN-XiaoxiaoNeural` 之类，或克隆音色名） |
| `ai_mode` | `local` / `cloud` |
| `ai_cloud_key` / `ai_cloud_model` | 云端大脑的 Key 与模型名 |
| `ollama_model` | ollama 里的模型名，如 `qwen2.5:1.5b` |
| `scale` | 人物大小（1.0 = 100%） |
| `preload_local` | 启动时是否预热本地模型，默认 `false` |

完整字段见 `config.example.json` 与 `USER_GUIDE_zh.md` 第十节。

---

## 常见问题

**双击没反应 / 停在启动界面**
看 `%TEMP%\pet_ask.log` 和 `%TEMP%\pet_crash.log`。新版启动约 1 秒；超过 30 秒没画面，把这两个日志的最后几十行发出来。

**在别的窗口打字就崩**
确认配置里 `ime_letters` 是 `false`。为 `true` 时会跨进程读输入框的 UIA 树，部分软件下会原生崩溃（access violation），所以默认关。

**`ResolutionImpossible`**
`opencv-python` 新版要 `numpy>=2`，`f5-tts` 在 3.10 下要 `numpy<=1.26.4`。声音克隆那条链里不要装 opencv，或固定 `numpy==1.26.4`。

**端口被占**
`11434`（本地大脑）、`11435`（声音克隆）被占时，关掉占用进程或改端口。

**一台电脑能开两个吗**
不能。文件锁 + 窗口标题双重判断，只允许一只；想强开加 `--allow-dup`。

---

## 命令行参数

```bat
python pet.py [--slot girl|boy] [--pos left|right] [--allow-dup] [--preview 图片路径]
```

`--preview` 只做渲染预览，不开窗、不连服务，适合调试形象与嘴位。

---

## 许可证

MIT，见 [LICENSE](LICENSE)。

用到的第三方项目与协议：

- [F5-TTS](https://github.com/SWivid/F5-TTS)（MIT）——声音克隆
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)（MIT）——语音识别
- [edge-tts](https://github.com/rany2/edge-tts)（GPL-3.0）——在线音色
- [Qt for Python / PySide6](https://doc.qt.io/qtforpython/)（LGPL-3.0）
- [ollama](https://github.com/ollama/ollama)（MIT）——本地大模型

仓库里不含任何模型权重；角色立绘只留目录说明（按上面「资源」一节自行放回）。**离线语音包是随仓库的**（`voice_pack/`、`voice_local/`，网页上传版为 `voice_offline.zip`），断网也能直接出声。

---

## 说明

这个项目是从一台笔记本上的自用桌宠慢慢长出来的，代码风格以"能跑、好改"为主。欢迎提 issue 或 PR：换形象、加动作、接别的 TTS 都行。
