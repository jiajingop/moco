# MOCO 桌宠 · 程序端骨骼方案（放弃 Cubism，2026-12-18 用户拍板「走第三条」）

## 目标
按任意键（74 键，除小键盘）→ 对应手指自然落到那颗键上，带渐变。
不要 Live2D/Cubism。全部在 pet.py 里用 Python 实现。

## 素材
- 切件：`psd_src\split_A\part01.png` ~ `part21.png`（透明底，21 件）
  编号：嘴=10 卫衣=11 左袖=12 右袖=13 左手=14 右手=15 裙=16 腿=17/19 鞋=20/21
  （左/右指人物自身的左右；屏幕上左手在右、右手在左）
- 拼合参数：`tools_compose_pose.py` 的 `LAYOUT`（宽度%、中心xy%、旋转）
- 现有桌面图：`assets_lib\03_少女\` 1406×1677

## 渲染模型（Stage 1：2D 刚体分层 + 绕关节旋转）
每条肢体链 = 一串 sprite，每个 sprite 有：贴图、父节点、枢轴(px,py 归一化)、长度、角度。
绘制时自根向下累加变换，用 QTransform 做 paint 变换（`QPainter.setTransform` / `QTransform`），
**关键：用同一张贴图 + 每帧裁切不需要，直接整张旋转即可**（各件已分离，无裂缝问题）。

链：
- 躯干 root（不动）
- 左右臂：上臂(袖) → 前臂(袖下半/或整体袖旋转) → 手(整手)
  Stage 1 只做 2 段：肩关节、腕关节
- 手指：Stage 2 才拆（`tools_cut_fingers.py` 从 hand PNG 按列切，但要先检查是否有指缝，
  若手指粘连则改用 image_gen 单独生成单手五指分开图，不再从并拢图硬切）

## 触键求解（核心，与渲染解耦）
1. 键盘四角标定已存在：`assets_lib\03_少女\keyboard_quad.json`
   bl[41.2,55.5] br[81.2,52.2] fr[82.0,57.8] fl[41.6,60.2]（百分比）
2. 每个键的 UV 在 `KB_KEY_UV`（74 键，u,v ∈ 0..1），映射到四边形的双线性插值 → 屏幕点 P_key
3. 指法表 `KEY_TOUCH` / `key_touch(name)` → (side, finger)
4. 逆解：肩关节固定 S，臂总长 L1+L2，腕目标 = P_key - 指长偏移
   两段 IK（余弦定理），求出肩角与肘角。超出可达域时夹到最近点（不要顶满上限）。
5. 手指 Stage 2：指根固定，指尖要落在 P_key，按 target 计算每节角度（简化：单关节旋转整指）

## 渐变
按键 → 目标角度；每帧 `ang += (target-ang)*0.25`（指数趋近），抬手回位。
多键同时按下：取优先级（最新按下的键）/或按手指各管各的（每指独立目标）。

## 落地步骤
1. `bone_rig.py`：链定义 + IK + 角度积分；纯计算，无 IO，可单测
2. `bone_render.py`：把链画到 QPixmap（离屏可测，输出 jpg 检查）
3. pet.py 接线：替换现有 `_paint_loose` 里的手/臂贴图绘制，配置项 `rig_bone=True`
4. 自检：`tools_check_bone.py` 逐键截图，检查指尖是否落在键上（复用 tools_check_finger 思路）

## 注意
- 现有 `key_finger` 逐指定点实测更假（左手横穿半个键盘）→ 新方案靠 IK 摆臂，不要再整手平移
- 手必须落在键盘上才成立；当前拼合图里两只手偏高（在裙/桌沿），需要先修 `LAYOUT` 里手和袖的位置
- 用户偏好：ComfyUI 相关脚本放 `E:\Comfy-Desktop\gongJu`；桌宠在 `desktop_pet\`
