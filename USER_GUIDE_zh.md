# 桌面萌宠「MOCO」完整说明

一只常驻桌面的女娃：会念字、会说话、会跟着你敲键盘打节奏、会听你说话并回答，能用**你自己的声音**说话，右上角还挂着一支透明的小温度计。

- 程序目录：`本仓库根目录`
- 主程序：`pet.py`（单文件，只保留「女娃」这一位形象）
- 最后更新：2026-12-14

---

## 一、五分钟上手

1. 双击 **`install.bat`** —— 建 `.venv`、装核心依赖，中途会问要不要装本地大模型、要不要装声音克隆（都可以先跳过，以后补）。
2. 双击 **`run.bat`** —— 她从屏幕右侧探头出来打个招呼，然后站到右下角。
3. **右键她**弹出全部功能；**左键按住拖**能挪位置；**滚轮**能缩放。
4. 想让她用你的声音说话：右键 → 声音与口型 → 声音 → 现场录一段（照稿念 12 秒）。

除了 Python 环境不需要别的东西。ffmpeg 只在"复制已有录音文件"和"播放音频文件"时才用，缺了她会提示。

---

## 二、目录结构

```
desktop_pet/
├─ pet.py                  主程序（界面、动作、口型、菜单全在这）
├─ ai_brain.py             本地大脑（把模型跑成 OpenAI 兼容接口，端口 11434）
├─ clone_tts.py            声音克隆服务（F5-TTS，端口 11435）
├─ chat_helper.py          聊天窗口读字 / 发消息的底层（Win32）
├─ env_check.py            「环境检测」面板
├─ download_model.py       下本地模型（走 hf-mirror）
├─ typing_watch.py         全局键盘监听（飘字、敲键声）
│
├─ install.bat            装环境（第一次跑这个）
├─ run.bat            启动她
├─ 启动AI大脑.bat          单开本地大模型服务（一般不用手点，她会自己拉）
├─ 下载AI模型.bat          下本地聊天模型
├─ 安装我的声音.bat        装 F5-TTS 声音克隆（约 3GB）
├─ 启动我的声音.bat        单开克隆服务（已在跑会提示，不重复开）
├─ 停止AI大脑.bat / 停止我的声音.bat
│
├─ config_girl.json        她的全部设置（位置、音色、城市、菜单开关都在这）
├─ config.example.json     设置模板，换机器时参考
│
├─ assets_girl/            立绘（闭嘴 + 张口两张，透明 PNG）
├─ voices/                 你自己攒的克隆音色：voices/<名字>/ref.wav + ref.txt
├─ voice_samples/          「我的声音」样本池 + master_ref.wav（自动生成）
├─ voice_out/              克隆合成出来的试听 wav（可随手清）
├─ voice/                  edge-tts 在线音色的播放缓存（可随手清）
├─ models/                 本地模型：whisper / Qwen / DeepSeek
├─ docs/                   气泡样式图等素材
├─ .venv/                  运行环境（桌宠 + 克隆 + 本地大脑都用这一个）
└─ USER_GUIDE_zh.md / README.md
```

**只有一个环境**：`.venv`。以前还有个 `venv-tts`，已经删掉，克隆和桌宠共用 `.venv`，省 1.4GB。

---

## 三、启动与退出

**启动**：双击 `run.bat`，等价于

```
.venv\Scripts\pythonw.exe pet.py --slot girl --pos right
```

**同一只只准开一只**：程序带单例锁（`.pet_girl.lock`）。重复双击不会再开第二份，也不会出现两份抢着写 `config_girl.json`、抢麦克风和端口的情况。真要再开一只调试，加 `--allow-dup`。

**退出**：右键 → 退出；托盘图标右键也能退。

**开机自启**：右键 → 开机自动出现（写注册表 `HKCU\...\Run\DesktopPet`）。

**怎么知道她在不在跑**：看右下角托盘，有小头像就是在跑。

---

## 四、右键菜单全解（v1.0 结构）

v1.0 把原来一长条平铺的三四十项压成了一级 11 项，同一类的东西都收进二级，找不到的功能先想它属于哪一类：

> 打个招呼 / 朗读 ▸ / 声音与口型 ▸ / 形象与外观 ▸ / 动作与快捷键 ▸ / AI 对话 ▸ / 聊天助手（微信/QQ）▸ / 环境与模型 ▸ / 启动与系统 ▸ / 退出

托盘图标、人物身上右键，出来的是同一份菜单。

### 4.1 打个招呼（试口型）

说一句固定问候、嘴动一遍，换图或调完口型后拿它验收最快。

### 4.2 朗读 ▸

| 菜单项 | 干什么 |
|---|---|
| 朗读文字… | 弹框输入一段，她念出来，口型跟着动 |
| 朗读剪贴板 | 念你现在复制的东西 |
| 朗读选中的文字（小键盘3） | 任意软件里选中文字，按小键盘 3 她就念 |
| 播放音频文件… | 选 wav/mp3 播，口型跟着音量走 |

### 4.3 声音与口型 ▸

**声音（在用：谁）** —— 标题直接写现在用的是谁，不用展开猜。展开后从上到下：

- **5 个官方在线音色**：晓晓（温柔女）、云希（自然男）、晓伊（少女）、云健（沉稳男）、辽宁小北（东北女）。走微软 edge 在线合成，不占显存、秒出，需要联网。
- **克隆引擎状态行**：
  - `✅ 克隆引擎 F5-TTS：已装好`（灰字，点不动）
  - `⚠ 权重有、运行库缺`（点它补装 pip 包）
  - `⬇ 未下载（约 1.3GB，点这里装）`
- **🗣 用我的声音（样本 N 秒）**：用 `voice_samples` 里攒的样本 + `master_ref.wav`
- **🗣 你的每个克隆音色**：`voices/` 下每个名字一项，点一下当场换
- **空位占位**：灰的 `＋ 空位 N`，提醒这个列表还能放很多个
- **🎙 现场录一段（照着念 12 秒）…**：见第八节
- **➕ 用一段录音复制新声音…**：选一个已有 wav/mp3，起名字，复制成新音色
- **✏ 重命名克隆音色** / **🗑 删掉某个克隆音色** / **📂 打开克隆音色文件夹**
- **重新生成我的参考音** / **清空我的声音样本**

**敲键声 ▸** —— 关 / 机械·青轴（脆响）/ 机械·红轴（闷响）/ 薄膜键盘（软）/ 打字机（金属）/ 木质闷响（轻），外加音量。只在她"跟着敲"的时候响。

**口型灵敏度 ▸** —— 嘴跟着我说话（听麦克风）/ 低（斯文）·中·高（夸张）/ 框一下嘴（换图后对不准用这个）/ 点一下嘴（大致对位）。

这一组下面还有五个开关：

- 双手跟着敲键盘
- 抬手幅度…
- 敲一下试试（自检）
- 飘字跟随真实键盘（你打什么她头顶飘什么）
- 字母从键盘键帽上冒出

### 4.4 形象与外观 ▸

第一行是灰字 **● 我的立绘（现在用的是哪张）**，只做标记、点不动。

| 菜单项 | 说明 |
|---|---|
| 用回立绘形象 | 从别的形象切回你这张立绘 |
| 修口型：让嘴部对齐 | 嘴的位置不对时重新校准 |
| 换一个形象（N 个，拖图进来就自动存） ▸ | 所有拖进来过的形象，点哪个当场换 |
| 打开形象文件夹… | 直接开 `assets_lib`，手动删/拷也行 |
| 大小（现在 X%，拖滑块调）… | 无级滑块，10%～190%，拖的时候实时变，松手即记住；也可以在她身上滚轮缩放（勾了「固定位置」时滚轮不生效） |
| 菜单透明度（现在 X%，拖滑块调）… | 菜单本身的透明底程度 |
| 保持在最上层 | 永远压在别的窗口上 |
| 🔒 固定位置（萌宠和温度计都不许拖） | 防手滑 |
| 温度计（挂在萌宠角上） | 温度计显示 / 隐藏 |
| 绿色代码墙（人物身后，不占地方） | 代码雨背景 |
| 　└ 模型思考时把想法滚到墙上 | 代码墙开着时才有意义 |

**注意**：v1.0 里菜单已经没有「换成我的立绘…」「换成张口的立绘…」这两个选图入口了。要换图，直接把图片**拖到萌宠身上**——程序会自动去背、找嘴、找键盘、存成一个新形象并换上。

出图按这个标准来：**竖版 1400×1670 左右、PNG、Q 版三头身、白发、斜坐在小木凳上、前面小书桌放白色键盘、双手轻搭键盘、背景纯色或透明、画面只有单个人物**。最好一次给两张（闭嘴 + 微张口），拖进去用第一张闭嘴、第二张张嘴。

### 4.5 动作与快捷键 ▸

只剩两项动作 + 两项管理：

- 朗读选中的文字（小键盘3）
- 语音对话（小键盘.）
- 改键位…
- 停掉当前动作

`敲键盘`、`发怒砸键盘` 这两个动作在 v1.0 下架了：菜单里没有、改键位对话框里没有、热键也不再响应（按小键盘 1、2 不会有反应）。打字时双手跟着敲的动作是「声音与口型 → 双手跟着敲键盘」，跟这两个动作无关，照旧可用。

### 4.6 AI 对话 ▸

最上面三项是日常用的：

| 菜单项 | 说明 |
|---|---|
| 跟它说话（小键盘.） | 按一下开录；说完停 2 秒自动发；再按一下「.」立刻发 |
| 聊天窗（打字聊，开着不关）… | 常驻聊天框，回车直接发，历史一直留着 |
| 回答念出来 | 回答是否用语音念 |

往下分四组：

- **大脑选哪个 ▸**：本机模型（不联网、不花钱）/ 云端大模型…（填 Key，里面有点去官网注册的链接）/ 灰字「现在：glm-4-flash-250414」。**没填 Key 时程序自动走本地**，不会亮着云端让你一打字就报错。
- **听我说话 ▸**：按住说话、松手就结束 / 录音时静音整个系统（BGM、视频别录进去）/ 一次录多久（3·5·8·10·15 秒）/ 打字问：句尾 `\` 或 `、` 或 `|` 就语音回答 / 飘我真正打出来的字（读输入框，不用拼音）/ 读到拼音时自动全选复制输入框 / 听到外语自动翻译成中文 / 外语：只念译文、不再回答。
- **本地大脑用哪个模型 ▸**：Qwen2.5-1.5B-Instruct（默认）/ DeepSeek-R1 蒸馏 1.5B（会先想、答得更绕）/ 大模型（ollama 里的 14B、32B，列本机已有）/ 不用 ollama（用桌宠自带大脑）/ 现在是什么状态。
- **连接与设置 ▸**：服务地址…（默认 `http://127.0.0.1:11434`）/ 给它起个名字…（默认 MOCO）/ 测试连接 / 清空对话记忆 / 灰字提示「第一步：双击 启动AI大脑.bat」。

### 4.7 聊天助手（微信/QQ）▸

盯住聊天窗口，来新消息就替你先拟一句（默认先问你、不自动发）。

- 盯着聊天窗口，来消息就回
- 显示识别框（绿框＝她现在看的地方）
- 手动框选识别区域 / 取消手框
- 盯哪个软件 ▸：自动识别（前台哪个就盯哪个）/ 微信 / QQ / 钉钉 / 飞书 / Telegram
- 自动回复（不用我确认就发）；自动回复时说明「主人不在」
- 回复末尾加「--MOCO」（署名）
- 回复后收窗时间…、现在看一眼（试识别）
- 回答时嘴边弹对话气泡
- **弹幕助手（还没测通，先关着）▸** —— 整个入口是灰的、点不动。里面是读屏弹幕那一套（开关、框选区域、扫描频率、只回答像问题的、现在认一次、刷礼物道谢、待答队列）。等测试通过再打开。

### 4.8 启动与系统 ▸

| 菜单项 | 说明 |
|---|---|
| 开机自动出现 | 开机自启 |
| 启动时从右边探头打招呼 | 入场动画 |
| 重播入场动画 | 再看一遍 |
| 状态：声音采集中（音量 0.xxx） | 麦克风实时音量，排查"她不听我说话"用 |

### 4.9 环境与模型 ▸

| 菜单项 | 干啥 |
|---|---|
| 环境与模型检测（装模型 / 查缺什么，联网下） | 打开那个大面板，见第九节 |
| 启动时预热本地模型（占显存约 1~2GB，默认关） | **默认关**。关着时启动完全不碰 ollama、不加载模型；勾上才会开机后台预热。真要说一句话时会临时预热一次，不受这个开关限制 |
| 打开本地模型（先起 ollama，再加载模型） | 装了 ollama → 先 `ollama serve`，再把模型读进显存（keep_alive 30 分钟）；没装 ollama → 拉起自带 `ai_brain.py`（11434），最多等 120 秒 |
| 重启本地模型（先关干净，再重新开） | 先杀 11434 上的进程和所有 `ollama.exe`，等 1.8 秒再重起 —— 显存不叠加，换模型或卡住时用 |
| 关闭本地模型（释放内存，连 ollama 一起关） | 杀 11434 监听进程 + `ollama.exe` + `ollama_llama_server.exe`，弹一句"内存释放（清了 N 个进程）" |

几个约定：

- **打开之前会自动清旧的**：避免同一个模型被加载两遍把显存吃光。
- ollama 和桌宠自带大脑**都用 11434**，只能活一个；有 ollama 就优先用它，`config_girl.json` 里的 `ollama_model`（默认 `qwen2.5:1.5b`）就是给它的模型名。
- 声音克隆服务（11435）**不会**被这一组动到 —— 想腾显存另外单独停（见 8.6）。

### 4.10 语言 Language ▸

界面语言四选一，**默认中文**：

| 菜单项 | 效果 |
|---|---|
| 中文 | 全中文界面（默认） |
| English | 菜单换成英文 |
| 日本語 | 菜单换成日文 |
| 한국어 | 菜单换成韩文 |

点一下就切，当前语言打勾。切完**不用重启**，下次右键打开菜单就是新语言；托盘提示、菜单里所有一级和二级项目一起变。

语言存在 `config_girl.json` 的 `lang` 字段（`zh` / `en` / `ja` / `ko`），下次启动照旧。

> 只换**界面上看得见的字**。角色名、克隆音色名、模型名、`.bat` 文件名这些属于你自己的数据，保持原样不译。对话内容不受影响 —— 跟她说什么语言，她就用什么语言答。

### 4.11 退出

关掉桌宠（托盘图标一起消失）。

---

## 五、聊天怎么用

### 三种问法

1. **按住说话**：按小键盘 `0` 不放，说话，松手 → 她听懂、回答、念出来。
2. **聊天窗打字**：右键 → 聊天窗（开着不关）。**打完字按回车直接发**，不用点按钮。
3. **句尾敲符号**（最顺手）：在任意输入框里打字，句尾加 `\`、`、`、`|`，她会把这句话当问题，语音回答。

### 署名规则

回复末尾自动带署名，用来分清"她自己想的"还是"云端模型的回答"：

- **云端模型回答** → `--MOCO 云`
- **本地模型 / 工具直答** → `--MOCO`

署名跟着「给它起个名字」走，改名后署名跟着改。聊天助手替你在微信/QQ 回复时末尾的 `--MOCO` 是同一个开关。

### 她"半天不理我"是怎么回事

程序里有两道保护，都会让你觉得"她卡了"，现在都调过：

- **两条消息之间至少 4 秒**：避免抢麦克风、抢输入框。连着问会排队，不会丢。
- **60 秒内最多 8 条**：超过就暂停，60 秒后自动恢复。
- **天气这类问题不进大模型**：说"天气""明天天气""北京天气"，直接查天气回你，秒回，不受上面两道限制。

另外加了**"先吱一声"**：思考超过 2 秒，先发一句「我正在思考，等等 --MOCO」，出了正式答案再发第二条。看到这句不是卡住，是她在想。

---

## 六、天气

没有单独的"天气"菜单，直接跟她说就行：

- `天气` / `今天天气` / `现在多少度`
- `明天天气` / `明天会下雨吗`
- `北京天气` / `贺州明天天气`（说城市名就查那个城市）

她按**本机 IP 自动定位**到你所在的城市，第一次记到配置里的 `city`，以后就用这个，不会每次乱跳。IP 定位和配置不一致时以配置为准（日志里会写"配置是贺州市，不乱改"）。

回答带：现在温度、体感、天气现象、今天温度区间、降雨概率、明天温度区间和降雨概率。

---

## 七、桌面温度计

一支迷你透明温度计，贴在萌宠**右上角**，默认 38×95 像素。

**从上到下显示**：

1. 天气图标 —— 晴挂太阳、多云/阴挂云、雨在云下面挂雨滴、雪挂雪花、雾挂雾条、雷阵雨挂闪电+云
2. 当前温度（例如 `8°`）
3. 竖向刻度尺，水银柱按温度爬升（-10℃～40℃ 映射到底部到顶部）
4. 城市名
5. 今天温度区间（例如 `8~15°`）
6. 明天温度区间 + 降雨概率（例如 `明天 8~14 41%`）

**怎么操作**：

右键温度计，菜单里有：

- **大小**：几档预设（现在用的是迷你档）
- **跟着萌宠**：贴左上 / 左下 / 右上 / 右下，或者"不跟，自己拖"
- **🔒 固定位置**：勾上就拖不动了
- **透明底 / 深色底**：切换底色
- **导出 PNG…**：导出一张透明底 PNG（想放到别处用就导）
- **隐藏温度计**：关掉（右键萌宠也能再打开）

另外：

- **按住 Ctrl 滚滚轮**：微调温度计大小（不按 Ctrl 滚动是透传，不会误改）
- 跟萌宠**联动**：萌宠缩放、移动、固定位置，温度计跟着走，始终贴着她那个角
- 勾了「🔒 固定位置（萌宠和温度计都不许拖）」以后，两只都拖不动

温度计是独立小窗口，透明底，不挡桌面图标。

---

## 八、声音克隆（用你自己的声音说话）

用的是 **F5-TTS 零样本克隆**：给一段 10 秒左右的干净人声 + 这段话说的是什么字，就能复制音色，不用训练。

### 8.1 第一次：装引擎

右键 → 声音与口型 → 声音 → `⬇ 克隆引擎 F5-TTS：未下载（约 1.3GB，点这里装）`，或者双击 `安装我的声音.bat`。

装完显示 `✅ 已装好`。装的是：`f5-tts` 库 + `torch cu128` + 权重（约 1.3GB，落在 `C:\Users\<你>\.cache\huggingface\hub\models--SWivid--F5-TTS`）。

### 8.2 现场录一段（推荐，最准）

右键 → 声音与口型 → 声音 → **🎙 现场录一段（照着念 12 秒）…**，弹一个框：

1. **起名字**（默认「我的声音」，可以改；以后在声音菜单里按这个名字选）
2. **照着框里的稿子念**：

   > 你好呀，我是MOCO。今天天气不错，风不大，正好坐下来聊聊天。你慢慢说，我一直在听。

3. 点「开始录音」→ 倒计时 3 秒 → 录 12 秒，下面进度条走满
4. 录完自动用 whisper 认一遍，跟稿子对比：
   - 对上 60% 以上 → 存好，**当场切成这个音色**，说一句给你听
   - 低于 60% → 提示"念得不太准，建议重录"

**为什么一定要照稿念**：克隆要同时给"参考音"和"这段音对应的文字"。以前是让 whisper 自己认，认错一个字，克隆出来就发飘。现在参考文字直接用稿子原文，这个误差没有了。所以照着屏幕念，比自由发挥准得多。

念的时候：别抢拍、别念错字、离麦克风一拳远、环境别太吵。

### 8.3 用已有录音复制

右键 → 声音与口型 → 声音 → **➕ 用一段录音复制新声音…**：选 wav/mp3 → 起名字 →（可选）填这段说的是什么 → 自动转 24k 单声道存进 `voices\<名字>\`，并切过去。

### 8.4 管理

- 改名：`✏ 重命名克隆音色`
- 删除：`🗑 删掉某个克隆音色`
- 看文件：`📂 打开克隆音色文件夹`
- 每个音色就是 `voices\<名字>\ref.wav` + `ref.txt`（一行字），拷到别的机器上也能用

### 8.5 「我的声音」（自动攒样本）

你跟她说的话会被悄悄存成样本（`voice_samples\s_*.wav` + 同名 `.txt`）。攒够了她会合成 `master_ref.wav` 当参考音，菜单里 `🗣 用我的声音（样本 N 秒）` 就能用。

嫌样本杂，就手动放一段干净人声进去（`xxx.wav` + `xxx.txt`），点「重新生成我的参考音」。

### 8.6 克隆服务

`clone_tts.py` 是本地 HTTP 服务，端口 **11435**：

```
POST http://127.0.0.1:11435/tts
{"text": "要说的话", "ref": "参考音路径.wav", "ref_text": "参考音说的字"}
→ {"ok": true, "path": "合成出来的.wav"}
```

第一次用克隆音色时服务没起，她会自己拉起来（要等 40 秒加载权重），期间提示"克隆声音没合成出来（引擎起来了吗？）"，然后先用官方音色顶一句。也可以双击 `启动我的声音.bat` 手动起。

---

## 九、环境与模型检测

右键 → **🩺 环境检测（依赖 / 模型）…**，弹一个 860×620 的面板。

- 顶上三个按钮：**检测**（重新全查）/ **停止**（掐掉正在跑的安装）/ **安装勾选**（把打勾的缺项逐个装上）
- 中间清单分两段：
  - **环境 · 运行库**：torch（CUDA 版）、语音读写、F5-TTS 运行库、Faster-Whisper、transformers、PySide6、ffmpeg
  - **模型 · 权重**：F5-TTS 克隆权重、whisper 识别权重、Qwen2.5-1.5B、DeepSeek-R1-1.5B、Qwen2.5-3B、DeepSeek-R1-7B
- 每行四列：勾选框 / 条目 / 状态（绿色"已装好"、红色"缺，共 X GB"）/ 说明
- 底下是日志窗口，安装过程实时刷

缺什么勾什么，点「安装勾选」，串行下载安装（走 hf-mirror 国内镜像），中途能停。

---

## 十、配置文件 `config_girl.json`

所有状态都在这一个文件里，删了会重建（位置、音色要重设）。

| 键 | 现在 | 意思 |
|---|---|---|
| `x` / `y` | 1332 / 714 | 窗口左上角坐标 |
| `scale` | 0.62 | 大小（1.0 = 100%） |
| `voice` | `clone:我的声音` | 音色：官方名 / `master`（我的声音）/ `clone:<名字>` |
| `rate` | `+8%` | 语速 |
| `ai_name` | MOCO | 她的名字（自称 + 署名） |
| `ai_mode` | `cloud` | `local` 本地大脑 / `cloud` 云端 |
| `ai_cloud_model` | `glm-4.7-flash` | 云端用哪个模型 |
| `ai_cloud_provider` | `zhipu` | 智谱 |
| `ai_cloud_key` | 你的 key | 填自己的，别外传 |
| `local_model` | `ds` | 本地用哪个：`qwen` / `ds` / `3b` / `7b` |
| `ai_url` | `http://127.0.0.1:11434` | 本地大脑地址 |
| `ai_speak` | true | 回答念出来 |
| `ai_mic_seconds` | 3.0 | 一次录多久 |
| `hold_to_talk` | true | 按住说话 |
| `chat_watch_on` | true | 盯聊天窗口 |
| `chat_auto` | true | 自动回复（不用确认） |
| `chat_sign` | true | 回复带署名 |
| `chat_interval` | 2.5 | 扫聊天窗口的间隔（秒） |
| `danmu_on` | false | 弹幕助手开关 |
| `city` | 贺州市 | 天气用的城市 |
| `thermo_on` | true | 温度计显示 |
| `thermo_dock` | `right_top` | 温度计贴萌宠哪个角 |
| `thermo_zoom` | 0.22 | 温度计大小 |
| `thermo_clear` | true | 温度计透明底 |
| `pet_locked` / `thermo_locked` | false | 固定位置（不许拖） |
| `autostart` | true | 开机自启 |
| `sensitivity` | 0.7 | 口型灵敏度 |
| `binds` | 小键盘 ./1/2/3 | 四个动作键位（录音键是小键盘 .） |

改坏了直接把文件删掉重启，会生成一份默认的。

---

## 十一、命令行参数

```
.venv\Scripts\pythonw.exe pet.py [参数]
```

| 参数 | 意思 |
|---|---|
| `--slot girl` | 用哪个形象（目前只有 girl，对应 `assets_girl` + `config_girl.json`） |
| `--pos right` / `--pos left` | 初次出现站屏幕哪边 |
| `--allow-dup` | 允许同一只开第二份（调试用，平时别用） |
| `--preview <名字>` | 只渲染一张预览图然后退出 |

---

## 十二、脚本清单

| 脚本 | 干什么 | 什么时候用 |
|---|---|---|
| `install.bat` | 建 `.venv`、装核心依赖、问要不要本地模型和声音克隆 | 第一次，或换机器 |
| `run.bat` | 启动她 | 每天 |
| `安装我的声音.bat` | 装 F5-TTS + torch cu128 + 权重（约 3GB） | 想用自己声音时 |
| `启动我的声音.bat` | 单开克隆服务（已在跑会提示，不重复开） | 克隆不出声时手动起 |
| `停止我的声音.bat` | 关掉克隆服务 | 占显存时 |
| `下载AI模型.bat` | 下本地聊天模型（默认 Qwen2.5-1.5B，约 3GB） | 想离线聊天时 |
| `启动AI大脑.bat` | 单开本地大脑服务 | 一般不用手点，她会自己拉 |
| `停止AI大脑.bat` | 关掉本地大脑 | 省内存 |

---

## 十三、排障速查

| 现象 | 原因 | 怎么办 |
|---|---|---|
| 双击启动脚本没反应 | 上一只还在跑（单例锁挡住了） | 看托盘有没有头像；要重开先右键退出 |
| 她不理我 | 麦克风被别的软件占 / 键没绑上 | 右键看「状态」那行的音量，说话时数字要跳 |
| 半天不出声，只发「我正在思考」 | 网络慢或在等云端 | 等几秒；换本地模型试试 |
| 连着问几句后她不答了 | 触发 60 秒 8 条的限流 | 等 1 分钟自动恢复 |
| 克隆音色没声、改用官方音色了 | 克隆服务没起来 / 权重没下完 | 双击 `启动我的声音.bat`，看 `%TEMP%\clone_srv.log` |
| 声音像"另一个人" | 参考音太杂或念错字 | 重新「现场录一段」，照稿念，环境安静 |
| 云端答不出来 | key 过期 / 没额度 | 菜单 → AI 对话 → 云端免费模型，重选并填 key |
| 温度计不显示温度 | 没联网 / 城市解析失败 | 右键温度计刷新；确认 `city` 是对的 |
| 温度计 / 萌宠拖不动 | 勾了「固定位置」 | 右键取消勾选 |
| 口型对不上 | 换了立绘没重定位 | 右键 → 口型灵敏度 → 框一下嘴 |
| 换形象后变成方块 | 图不是透明 PNG | 用带 alpha 的 PNG，主体居中 |
| 弹框压住她 | 旧对话框没走避让 | 现在所有对话框都自动挪到她旁边；还有压住的告诉我 |

---

## 十四、模型与依赖：从哪下、放哪

**全部走国内镜像**，不用梯子。Python 包用华为云镜像，模型权重用 hf-mirror。

### 14.1 Python 依赖（安装脚本自动装，不用手动）

| 名字 | 版本 | 干什么 | 装到 | 命令 |
|---|---|---|---|---|
| PySide6 | ≥6.6 | 界面 | `.venv` | `pip install PySide6` |
| numpy | <3 | 数值 | `.venv` | `pip install "numpy<3"` |
| rapidocr-onnxruntime | ≥1.3 | 读屏 OCR（弹幕 / 聊天） | `.venv` | `pip install rapidocr-onnxruntime` |
| edge-tts | ≥6.1 | 官方在线音色 | `.venv` | `pip install edge-tts` |
| SoundCard | ≥0.4 | 麦克风采集 | `.venv` | `pip install SoundCard` |
| pillow / opencv-python | ≥10 | 图像处理 | `.venv` | `pip install pillow opencv-python` |
| faster-whisper | 最新 | 语音识别 | `.venv` | `pip install faster-whisper` |
| f5-tts | 1.2.0 | 声音克隆引擎 | `.venv` | `pip install f5-tts` |
| torch / torchaudio | **2.11.0+cu128** | 显卡算力 | `.venv` | `pip install torch==2.11.0+cu128 torchaudio==2.11.0+cu128 --index-url https://download.pytorch.org/whl/cu128` |
| transformers | ≥4.40 | 本地模型加载 | `.venv` | `pip install transformers` |
| accelerate / safetensors / huggingface_hub | — | 本地模型加载 | `.venv` | `pip install accelerate safetensors huggingface_hub` |

镜像后缀：`-i https://mirrors.huaweicloud.com/repository/pypi/simple`

> ⚠ **踩过的坑**：`pip install f5-tts` 会顺手把 torch 降成 CPU 版。装完一定要回「环境检测」看 torch 那行还绿不绿；红了就重跑上面那条 cu128 命令。

### 14.2 模型权重（按需下）

| 模型 | 用途 | 大小 | 下载地址 | 放到哪 |
|---|---|---|---|---|
| **Systran/faster-whisper-small** | 语音识别（听你说话） | 464 MB | `https://hf-mirror.com/Systran/faster-whisper-small` | `models\whisper\`（自动下） |
| **SWivid/F5-TTS**（F5TTS_v1_Base） | 声音克隆 | 1.3 GB | `https://hf-mirror.com/SWivid/F5-TTS` | HF 缓存 `~\.cache\huggingface\hub\models--SWivid--F5-TTS`（自动下） |
| **Qwen/Qwen2.5-1.5B-Instruct** | 本地大脑（默认档） | 约 3 GB | `https://hf-mirror.com/Qwen/Qwen2.5-1.5B-Instruct` | `models\Qwen2.5-1.5B-Instruct\` |
| **deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B** | 本地大脑（会先想） | 约 3 GB | `https://hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B` | `models\DeepSeek-R1-Distill-Qwen-1.5B\` |
| **Qwen/Qwen2.5-3B-Instruct** | 本地大脑（更聪明） | 约 7 GB | `https://hf-mirror.com/Qwen/Qwen2.5-3B-Instruct` | `models\Qwen2.5-3B-Instruct\` |
| **deepseek-ai/DeepSeek-R1-Distill-Qwen-7B** | 本地大脑（最强，8G 显存要靠内存卸载） | 约 15 GB | `https://hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-7B` | `models\DeepSeek-R1-Distill-Qwen-7B\` |

**一键下**（推荐，自动走镜像、断了能续）：

```
.venv\Scripts\python.exe download_model.py qwen    # Qwen2.5-1.5B
.venv\Scripts\python.exe download_model.py 1.5b    # DeepSeek-R1 1.5B
.venv\Scripts\python.exe download_model.py 3b      # Qwen2.5-3B
.venv\Scripts\python.exe download_model.py 7b      # DeepSeek-R1 7B
```

也可以双击 `下载AI模型.bat`，或在「环境检测」里勾上再点「安装勾选」。

**手动下**：浏览器打开上表 hf-mirror 链接 → Files 页 → 下 `config.json`、`tokenizer*`、`*.safetensors`，按原目录结构摆进 `models\<仓库名>\`。别下 `pytorch_model*.bin`（旧 bin 格式，软件不用）。

### 14.3 云端模型（不用下载，要 key）

| 家 | 模型 | 注册 / 拿 Key 的网址 | 备注 |
|---|---|---|---|
| 智谱 AI | `glm-4-flash-250414`、`glm-4.7-flash`、`glm-4-flash` | open.bigmodel.cn/usercenter/apikeys | 免费额度，4.7-flash 更聪明但容易限流 |
| 火山方舟（豆包） | `doubao-seed-1-6-flash-250828`、`doubao-lite-4k` | console.volcengine.com/ark | 有免费额度，要先开通模型 |
| 硅基流动 | `Qwen/Qwen2.5-7B-Instruct` | cloud.siliconflow.cn/account/ak | 注册送额度 |
| 阿里云百炼 | `qwen-flash` | bailian.console.aliyun.com | 有免费额度 |
| 腾讯混元 | `hunyuan-lite` | console.cloud.tencent.com/hunyuan/api-key | 免费 |
| OpenRouter | 各种 `:free` 结尾的模型 | openrouter.ai/keys | 要能连外网 |

**怎么填**：右键 → AI 对话 → 大脑选哪个 → **云端大模型…**。弹出的窗里左边选一家，右边直接显示这家用的模型名、接口地址，还有一条蓝色的「🌐 去 智谱 AI 注册 / 拿 API Key」——点一下用默认浏览器打开注册页，注册完把页面上的 Key 粘到下面输入框，点「保存并使用」就接上了。

没有 Key 的时候，你在聊天框里直接选"云端 xxx"或者打字发一句，也会自动弹这个窗，不用自己去翻菜单。

key 存在 `config_girl.json` 的 `ai_cloud_key`，**别把配置文件发给别人**。想换回本机模型：右键 → AI 对话 → 大脑选哪个 → 勾「本机模型」。

### 14.4 系统软件

| 名字 | 干什么 | 从哪下 | 备注 |
|---|---|---|---|
| **FFmpeg**（9.x） | 音频转码（复制录音、播 mp3） | `https://www.gyan.dev/ffmpeg/builds/` 或 `winget install Gyan.FFmpeg` | 装完要能 `ffmpeg -version`，得在 PATH 里 |
| **NVIDIA 驱动**（621.x） | 显卡算力 | `https://www.nvidia.cn/drivers/` | 装完 `nvidia-smi` 能看到显卡 |
| **VC++ 运行库** | 个别 dll 依赖 | 微软官网 | 一般系统自带 |

### 14.5 各组合吃多少显存（RTX 4060 Laptop 8G 实测参考）

| 组合 | 显存 | 说明 |
|---|---|---|
| 桌宠本体 + edge 音色 | < 0.5 GB | 最省，纯在线合成 |
| + whisper small | 约 1.2 GB | 听你说话 |
| + F5-TTS 克隆 | 约 2.5 GB | 用你的声音 |
| + 本地大脑 1.5B | 约 4.5 GB | 全本地离线 |
| + 本地大脑 7B | 会溢出 | 要靠 CPU 卸载，很慢，8G 卡不推荐 |

---

## 十五、这次整理动了什么

**删掉的**（共省 1.39 GB）：

- `venv-tts/`（1.42 GB）—— 旧的第二套声音环境，已并入 `.venv`
- `models/F5-TTS/`（空目录）、`开源模型上传/`（旧残留）、`__pycache__/`
- `config.json`（旧配置；带 `--slot girl` 启动时根本不读它，只读 `config_girl.json`）
- `voice/*.mp3`（在线音色播放缓存）、`voice_out/*.wav`（克隆试听产物）—— 都会自动再生

**改掉的**：

- `安装我的声音.bat` / `启动我的声音.bat` / `install.bat` / `下载AI模型.bat` 全部改用 `.venv`，不再碰 `venv-tts` 和 ComfyUI 的 python
- `启动我的声音.bat` 加了"已在跑就不重复开"的端口检查
- 桌宠加了**单例锁**，同一只开不出第二份
- `download_model.py` 支持 `qwen / 1.5b / 3b / 7b` 四档
- 「环境检测」里四个本地模型的缺项，现在能勾选一键下载
- `config_girl.json` 的 `local_model` 从无效值 `7b` 改成 `ds`（唯一下完整的本地模型），`ai_mode` 改回 `cloud` + `glm-4.7-flash`

**还留着没动的**（占地方但可能是你要的，确认后再删）：

- `models/DeepSeek-R1-Distill-Qwen-7B/` 325 MB —— 只下了个开头（7B 要 15GB）。要么续下，要么删
- `GPT-SoVITS\` 36 MB —— 早先试的另一条克隆路线，已放弃（最终用 F5-TTS）

---

## 十六、安装包 v1.0（全功能版：装到别的电脑 / 虚拟机）

成品：`MOCOAI_安装程序_v1.0.exe`（Releases 里的安装包）

### 16.1 包里有什么、没有什么

| 有 | 没有（故意不放） |
|---|---|
| 桌宠本体（已编译成 exe，不用装 Python） | 重依赖（torch / transformers / faster-whisper / F5-TTS） |
| 女娃立绘、图标、温度计、对话框全套 | 本地大模型权重（几个 G，自己拷或面板里下） |
| `runtime\python-embed.zip` + `get-pip.py`（便携 Python 3.10，约 8 MB） | 任何云端 Key、你的克隆声音、聊天记录 |
| 四个脚本：`ai_brain.py` / `asr_once.py` / `clone_tts.py` / `download_model.py` | ollama |

关键点：**依赖不打包进 exe，而是装的时候从网上下**。包里只带一个"能跑 pip 的小 Python"，其余全在面板里点着装。

### 16.2 装完第一件事：点"安装依赖"

右键菜单 → **安装依赖（环境检测：缺什么装什么，联网下）**（就在"打开本地模型"上面）→ 面板里缺的运行库已经自动勾好 → 点「安装勾选」。

首次点安装会自动做三步：

1. 把 `runtime\python-embed.zip` 解到安装目录的 `engine\`（生成 `engine\python.exe`）；
2. 用 `get-pip.py` 给这个便携 Python 装上 pip；
3. 按勾选联网 `pip install`，装进 `engine\Lib\site-packages`。

torch 走 CUDA 源（`download.pytorch.org/whl/cu128`），2～3 GB，慢是正常的；日志区会滚进度，随时能点「停止」。

装完 exe 自己就会用 `engine\python.exe` 起本地大脑和语音识别——不需要源码版，也不需要你的 `.venv`。

### 16.2.1 面板装不上？用安装目录里的三个 .bat（最稳）

面板是"一条命令跑到底"，网络抖一下或某一步卡住，看起来就像装不上。安装目录里放了三个双击就能用的备用方案，输出直接打在黑窗口里，卡在哪一步一眼就看出来：

| 文件 | 干什么 |
|---|---|
| `一键安装依赖.bat` | 展开便携 Python → 装 pip → 装 torch(CUDA) → 装声音/识别/模型加载 → 装 F5-TTS → 最后自检打印每项版本 |
| `修复torch-CUDA.bat` | 自检时发现「CUDA可用 False」，跑这个强制重装 CUDA 版 torch |
| `安装模型.bat` | 菜单式选模型：1=Qwen1.5B、2=DeepSeek1.5B、3=Qwen3B、4=DeepSeek7B、5=whisper、6=F5-TTS 权重、9=看已下好哪些 |

用法就一句话：**双击 `一键安装依赖.bat`，等它自己跑完**。中断了再双击一次，已经下好的不会重下。

几个说明：

- 装之前它会检查 `runtime\python-embed.zip`；万一包里没带，它会自己去 python.org 下这个 8MB 的包。
- `engine\` 目录可以随时删掉重建，删了重跑 bat 就干净重来（已下的模型在 `models\`，不受影响）。
- 老的「F5-TTS 克隆权重」那一条以前是"起克隆服务顺便拉权重"，会让日志停在那条命令上像是卡死；现在改成只下 `F5TTS_v1_Base` 这一套（约 1.3GB），不再起服务。
- ffmpeg 只是视频转码用，没装也能说话、能克隆。

### 16.3 本地模型怎么来

- **模型不默认勾**（避免手一滑下几个 G）。要哪个自己在"模型·权重"组里勾上，再点「安装勾选」。
- 模型也可以不在这下：直接把整个 `Qwen2.5-1.5B-Instruct` / `DeepSeek-R1-Distill-Qwen-*` 目录拷进安装目录的 `models\`。
- 想省空间：勾上不要的模型 → 点红色「删模型」（会弹确认，告诉你一共多少 GB）。
- 用 ollama 也行：装 ollama 后菜单"打开本地模型"会自动先起 `ollama serve` 再灌模型。

### 16.4 一台电脑只能开一只

锁文件固定在 `%LOCALAPPDATA%\DesktopPet\pet.lock`，**跟安装目录无关**：源码版和安装版各开一只也会被拦，会弹"MOCO：已经有一只在跑了"。强杀进程后 15 秒自动解封。

虚拟机里是另一台电脑，锁互不影响——物理机和虚拟机可以各跑一只。

### 16.5 卸载

开始菜单 → MOCO → 卸载；或 `设置 → 应用 → MOCO`。卸载会删掉安装目录（连同里面的 `voices\`、聊天记录）——有要留的声音先拷出来。

### 16.6 迁移到另一台机器

直接把 `桌面萌宠纯净版` 里那个 exe 拷过去装最省事。如果你是"绿色搬运"（不想装）：把 `dist_exe\MOCOAI\` 整个目录拷走，双击里面的 exe 也能跑——但开机自启要自己往 `shell:startup` 放快捷方式。

---

## 十七、依赖与模型从哪下（网慢/想手动装看这里）

面板里点「安装勾选」是自动的，下面这张表是为了让你知道它在往哪拉、拉不下来时去哪手动拿。**全部走国内镜像 `hf-mirror.com`**。

### 17.1 运行库

| 东西 | 装到哪 | 下载地址 |
|---|---|---|
| Python 3.10 便携版 | `engine\` | 已在包内 `runtime\python-embed.zip`；官方 python.org/downloads/windows |
| pip | `engine\Lib\site-packages` | 已在包内 `runtime\get-pip.py`；官方 bootstrap.pypa.io/get-pip.py |
| torch（CUDA 12.8） | `engine\` | pytorch.org/get-started/locally → `download.pytorch.org/whl/cu128` |
| torchaudio / soundfile | `engine\` | pypi（`pip install torchaudio soundfile`） |
| F5-TTS | `engine\` | pypi `f5-tts`；源码 github.com/SWivid/F5-TTS |
| faster-whisper | `engine\` | pypi `faster-whisper`（自带 ctranslate2，不需要额外装 CUDA 库） |
| transformers | `engine\` | pypi `transformers` |
| ffmpeg | 系统 PATH | gyan.dev/ffmpeg/builds 的 essentials 版，或 `winget install Gyan.FFmpeg` |

### 17.2 模型权重

| 模型 | 放哪 | 下载地址 | 大小 |
|---|---|---|---|
| Qwen2.5-1.5B-Instruct | `models\Qwen2.5-1.5B-Instruct` | hf-mirror.com/Qwen/Qwen2.5-1.5B-Instruct | ≈3 GB |
| Qwen2.5-3B-Instruct | `models\Qwen2.5-3B-Instruct` | hf-mirror.com/Qwen/Qwen2.5-3B-Instruct | ≈6 GB |
| DeepSeek-R1-Distill-Qwen-1.5B | `models\DeepSeek-R1-Distill-Qwen-1.5B` | hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B | ≈3.4 GB |
| DeepSeek-R1-Distill-Qwen-7B | `models\DeepSeek-R1-Distill-Qwen-7B` | hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-7B | ≈15 GB |
| F5-TTS 权重 | `models\HF_HUB\models--SWivid--F5-TTS` | hf-mirror.com/SWivid/F5-TTS | ≈1.3 GB |
| faster-whisper small（识别） | `models\whisper` | hf-mirror.com/Systran/faster-whisper-small | ≈0.5 GB |
| ollama 本体 | 系统 | ollama.com/download | ≈1 GB |

### 17.3 手动下的通用办法

装了 `engine\` 之后，用它的 pip 拉 HF 上的东西（走镜像）：

```bat
set HF_ENDPOINT=https://hf-mirror.com
engine\python.exe -m pip install huggingface_hub
engine\python.exe -m huggingface_hub.commands.huggingface_cli download Qwen/Qwen2.5-1.5B-Instruct --local-dir models\Qwen2.5-1.5B-Instruct
```

也可以直接开浏览器进 `hf-mirror.com/仓库名/tree/main`，把 `*.json`、`*.safetensors`（或 `*.bin`）全下下来，按同样目录结构摆进 `models\`，效果一样。
