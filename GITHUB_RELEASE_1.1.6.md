# MOCO 桌宠 v1.1.6

桌面上的白发少女：会看你敲键盘、会跟着打字、会说话对口型，键盘和鼠标都是画面里长出来的。

这一版把**桌子做成真的**——手底下铺一块实木桌面，木纹能换材质、调旋转、调不透明度，桌面上摆一块鼠标垫，屏幕里那只鼠标压在垫子上跟着真光标走、点击泛涟漪；同时把**EXE 里「没鼠标 / 桌面是空的 / 桌面面板不对」三个老毛病一次修掉**，菜单与独立窗口的英 / 日 / 韩 / 繁體全部补齐。

## 这一版改了什么

### 桌面：木纹桌面 + 鼠标垫
- **木纹桌面**：右键 › 键盘和鼠标 › 桌面木纹。开关、14 种内置材质、自定义图案（png/jpg）、图案旋转 −180°~180°、不透明度、纹路方向、桌面大小 5~80、两步位置向导、自定义颜色、恢复默认布局。
- **鼠标垫**：开关、大小、方向、高矮、颜色、自定义图案；垫子不跟光标跑，只有鼠标跟着动。
- **鼠标**：跟着真光标轻轻移动并带一点倾斜；在她身上按左/右/中键，画面里那只鼠标泛涟漪、对应那只手抬一下。

### EXE 三个老毛病（本次重点）
| 问题 | 原因 | 现在 |
|---|---|---|
| EXE 里没鼠标、没鼠标垫 | 打包脚本只收了 `assets_lib`，`assets_shared` 与 `键盘鼠标动作` 没进包 | 两个目录进包；首次运行逐文件补齐到 exe 旁边 |
| 素材读了临时目录 | 几处路径用 `__file__`，打包后指向 `_MEI`，关掉就清空 | 统一改成 exe 所在目录，素材放得住、也能自己换 |
| 桌面面板不对（木纹糊腿、凳子球鞋乱入） | `scene_lock` 默认 True，新包没配置就叠上旧坐姿场景 | 默认关掉 + 一次性迁移；包内带调好的出厂配置 |

### 桌面镂空与鼠标垫
| 问题 | 原因 | 现在 |
|---|---|---|
| EXE 里上半边三角形被木纹糊住 | 裁剪用 `setClipPath`，打包后不稳定 | 改成 `QRegion` 裁剪：只画 `desk_poly` 以内，poly 之外一律透明 |
| EXE 鼠标垫变成一块巨大蓝垫 | `--slot girl` 读 `config_girl.json`，首次只拷了 `config.json` | 种子同时写两份配置，实测 `pad_w=21.50 cy=80.00 rot=15.00` |

### 飘字母与键盘编辑器
| 问题 | 原因 | 现在 |
|---|---|---|
| 打字看不到飘字母（源码和 EXE 都是） | 上一轮为躲 EXE 白字，`spawn_letter()` 被整段掏空、letter 绘制分支被删 | 两处恢复；白字改用「像素字号 + 多族回退 + 无描边」，EXE 实测彩色清晰 |
| EXE 里打不开键盘/飘字编辑器 | 编辑器是外部 .py，打包后找不到 | 新增 `--tool key_glow_editor` 宿主入口，用 EXE 自己开独立进程 import 编辑器 |

### 四种语言补齐
英 / 日 / 韩的菜单、独立窗口（翻译窗、聊天窗、圈嘴框、改键位…）中文残留清零，繁體按台湾用词整句转换；14 个木纹材质名也补了。

### 精简
一级菜单去掉「镜像（坐对面）」；发行版不再带管理员模式（`ADMIN_MODE=False`，代码保留）。

## 下载

| 文件 | 体积 | 说明 |
|---|---|---|
| [`MOCOAI_v1.1.6.exe`](https://github.com/jiajingop/moco/releases/download/1.1.6/MOCOAI_v1.1.6.exe) | 170.7 MB | **推荐**。安装程序，一路下一步，装完约 350 MB，自带 Python |
| [`MOCOAI_v1.1.6_目录版.zip`](https://github.com/jiajingop/moco/releases/download/1.1.6/MOCOAI_v1.1.6_目录版.zip) | 189.3 MB | 免安装，解压出 `MOCOAI\`，双击 `MOCOAI.exe` 或 `启动MOCO.bat`，不写注册表 |
| [`MOCOAI_v1.1.6_portable.exe`](https://github.com/jiajingop/moco/releases/download/1.1.6/MOCOAI_v1.1.6_portable.exe) | 186.9 MB | 单文件，拷 U 盘就走；首次启动解包慢 20~30 秒 |
| [`MOCO-Desktop-Pet_v1.1.6_源码.zip`](https://github.com/jiajingop/moco/releases/download/1.1.6/MOCO-Desktop-Pet_v1.1.6_源码.zip) | 142.0 MB | 源码，含五语言手册 |
| [`MOCOAI_v1.1.6_网页上传版.zip`](https://github.com/jiajingop/moco/releases/download/1.1.6/MOCOAI_v1.1.6_网页上传版.zip) | 170.7 MB | 安装包压成 zip，给不收 .exe 的渠道用 |
| `MOCOAI_v1.1.6_test.exe` | 170.7 MB | 安装包改名，专门验更新链路，装完版本仍是 1.1.6 |
| [`SHA256SUMS.txt`](https://github.com/jiajingop/moco/releases/download/1.1.6/SHA256SUMS.txt) | 1 KB | 全部附件校验值 |

## 校验

```
be930a9c6c34a29b22ce1ba7189e80ae5bb0af0a14db0218c2c77b5f829eedc0  MOCOAI_v1.1.6.exe
800ff3b79d193e3df21a8ecb2a00738119251245f3e76390f10bf1d2b2db06cc  MOCOAI_v1.1.6_目录版.zip
2496da117f4573ed727ec915ed58e05d5a475accc2433d5ae1d612095f743720  MOCOAI_v1.1.6_portable.exe
45802b1e86dc074ee7dfe381f4f276a6033abe693b71054c561e12da287ce77c  MOCO-Desktop-Pet_v1.1.6_源码.zip
1a95f4ed37ed073b81805d51c87366e6d89b082082f727119a789baa23437168  MOCOAI_v1.1.6_网页上传版.zip
```

Windows 上核对：`certutil -hashfile MOCOAI_v1.1.6.exe SHA256`。

## 装与跑

1. 下 `MOCOAI_v1.1.6.exe`，双击一路下一步（默认装到 `D:\MOCOAI`，可改）。
2. 装完自动启动，人物出现在屏幕右下角；右键人物进菜单。
3. 不想要安装：下目录版 zip，解压双击 `MOCOAI.exe`。
4. 老版本覆盖安装：配置、聊天记录、形象、音色都在原目录，不丢。

**系统要求**：Windows 10 / 11 64 位；内存 4 GB 起（本地大模型聊天要更多）；不用装 Python。

## 已知问题

- 单文件版首次启动要解包，比目录版慢 20~30 秒。
- 「保存口型框」偶尔会在日志里报 `bw` 未定义（不影响使用，下一版修）。
- 计划任务 `MOCO_Admin`（无触发器，不会自启）需管理员权限才能删。

---

- 完整逐条说明：仓库内 `RELEASE_NOTES_1.1.6.md`（另有 繁體 / EN / JA / KO 四份）
- 更新日志：`CHANGELOG.md`
- 使用手册：`使用说明.md` / `USER_GUIDE_EN.md` / `USER_GUIDE_JA.md` / `USER_GUIDE_KO.md`
