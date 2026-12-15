# 《图灵之恋（Turing Love）》1080p 帧锁 2D 二创 MV 工作流 & AE 2022 切片工程模板

> **7 切片帧锁架构（5299 帧 / 24fps CFR / 0 帧漂移 / 0 样本音画滞后）· 6 份开箱即用 AE 2022 `.aep` + `.jsx` · 零镂空底角探头 · 官方式 16:9 & 4:3 双版封面 · 可复用 AI Skill**

<p align="center">
  <img src="showcase/turing_love_v2_cover_1080p.jpg" alt="图灵之恋 Claude娘 x DeepSeek娘 官方风格 16:9 封面" width="760" />
</p>

- **B 站 2P 合集（P1 流程拆解 + P2 3 分 41 秒完整 1080p 成片）**：[BV15PUKzyE5d](https://www.bilibili.com/video/BV15PUKzyE5d)
- **GitHub Releases 一键包**：[v1.0.0 (`turing-love-mv-workflow-v1.0.0.zip`)](https://github.com/youxin484/turing-love-mv-workflow/releases/latest)

本仓库完整开源 **《图灵之恋（Turing Love）· Claude 娘 × DeepSeek 娘》**（`1920×1080 / 24fps CFR / 5299 帧 / 03:41 / CRF 12 / 7 切片无缝拼接 / 0 帧漂移 / 0 样本音频滞后`）的完整生产工程、6 份 After Effects 2022 `.aep` 切片模板与 `.jsx` 自动构建脚本、Pillow 2× 超采样资产锻造与双版封面生成器、自动化 QA 门禁以及全局复用的 `2d-fan-mv-studio` Skill。

<p align="center">
  <img src="showcase/turing_love_6grid.jpg" alt="图灵之恋 6 幕实机成片展示" width="860" />
</p>

---

## 核心技术亮点（13 轮迭代 `v2.0 → v2.13` 实战沉淀）

1. **7 切片帧锁架构 + 单轨连续母带合片**
   - 将全片 5299 帧拆为 7 段逻辑切片（Step 2 开场/A1/B1 → Chorus 1 → Step 3A/3B 间奏与漫画 → Step 4 A2/B2 → Chorus 2 → Outro），各切片帧数精确加总 `== 5299`，由 `v2/assemble_master_v2.py` 统一对齐单轨连续 `source/audio.wav` 封装为 CRF 12 母带，强门禁校验 PTS 均匀网格、音频 `0-sample lag`（`corr > 0.998`）与跨切片接缝转码差 `<= 3/255`。
2. **零摆动原片像素位移追踪（`chorus_choreo.py` + `split_duo_point.py`）**
   - 严禁机械左右摇晃或果冻缩放：主舞角色恒定 `Rotation = 0°`、`motionBlur = false`，严格追踪原片动作切点、长停顿与 `(dx, dy)` 位移曲线；通过互相关实测出副歌 2 相对副歌 1 的精确 **`-2` 帧全局偏移**，由单一真源同步生成两段副歌。
3. **底角旋转客串「数学级零镂空」公式 & 喊话贴纸倾角锁定**
   - 旋转 `±14°` 探头时底角抬升公式：`cy = ceil(1080 + (W_disp / 2) * sin(|tilt|) + 14)`，AE 门禁逐层断言较高一侧旋转底角 `y_high >= 1080`（`0.0 px` 底部白缝）；`\ Question! /`、`\ Answer! /`、`\ 证明吧！ /` 喊话贴纸倾角与同侧角色严格平行（左 `+14°` / 右 `-14°`）并随身同步缩回。
4. **整列固定字号排版 & HSV 零粉门禁（`pinkgate.py`）**
   - 彻底解决中英混排竖列文字（如 `DeepSeek娘`）逐字拉齐导致小写 `e` 膨胀的问题：整列锁定同一字号并强断言 `ink_height('S') / ink_height('e') >= 1.25`；所有自制底板、UI、歌词、封面强制过 `pinkgate.pink_px == 0` 门禁（蓝 `#2D6BFF` × 橙 `#FF7A2F` 硬双色分界，仅豁免官方多色客串立绘）。
5. **跨切片接缝逐字节复用 + 隐形单帧白闪消灭门禁**
   - 跨硬切接缝逐字节（SHA-256）复用上游底板与 `lf=644` 交接底板（`mean_diff == 0.000000`），并对每处接缝前后 ±10 帧做密集最大亮度扫描（`< 248`），彻底消灭肉眼易漏的 1 帧白闪。
6. **官方式 16:9（`1920×1080`）与 B 站原生 4:3（`1440×1080`）双版封面生成器**
   - `v2/make_cover_v2.py` 与 `v2/make_cover_4x3_v2.py` 在 2× 画布（`3840×2160` / `2880×2160`）绘制后 LANCZOS 降采样，4:3 版原生重排（绝不硬裁 16:9 切掉发丝与鲸鱼尾），强门控保证 `pink_px=0`、标题×立绘 `0 px` 重叠、双人眼线水平对齐误差 `<= 1 px`。

---

## 目录结构

```text
turing-love-mv-workflow/
├── v2/                                       # 完整 v2.13 生产工程（AE 2022 .aep/.jsx + Pillow 2x + QA）
│   ├── step2_v2.aep / chorus1_v2.aep / ...   # 6 份开箱可看结构的 AE 2022 切片工程 (.aep)
│   ├── build_*_v2.jsx                        # 6 份 AE 2022 ExtendScript 自动搭建脚本（含 Fresh-Handle 规范）
│   ├── build_*_assets.py                     # 6 份 2× 超采样 Pillow 底板/歌词/气泡锻造脚本
│   ├── chorus_choreo.py / split_duo_point.py # 副歌帧锁编舞与双人互指无缝拆半真源
│   ├── render_*_v2.ps1                       # 6 份串行构建 + aerender + ffmpeg 渲染封装脚本
│   ├── assemble_master_v2.py                 # 7 切片 CRF 12 母带总装 + 全接缝/音画硬门禁
│   ├── pinkgate.py / qa_*.py / verify_*.py   # HSV 零粉、音画零滞后、虹膜、接缝、帧锁互相关质检套件
│   ├── make_cover_v2.py / make_cover_4x3_v2.py # 官方风格 16:9 与 4:3 原生双版封面生成器
│   ├── *_v2_spec.json / *_manifest.json      # 全片各切片 JSON 规格书与资产清单
│   └── handoff/                              # 跨切片零误差交接底板 PNG
├── assets_norm/                              # 62 张统一锚点透明 RGBA 示例角色立绘（Claude × DeepSeek × 客串）
├── docs/                                     # 锁定规则书、v2.13 终版验收报告、接缝/封面笔记与画师契约
├── skill/2d-fan-mv-studio/                   # 可直接安装的全局 AI Agent Skill（SKILL.md + 硬规律参考）
├── showcase/                                 # 16:9 & 4:3 官方风格成品封面 + 6 幕实机拼图
└── source/                                   # 自备原曲音频（source/audio.wav）放置说明（不含版权音视频）
```

---

## 快速上手

### 1. 环境准备
- **Windows 10/11** + **Adobe After Effects 2022**（设置环境变量 `AE_DIR` 指向 `Support Files` 目录）
- **Python 3.10+** 与 **FFmpeg 8 / FFprobe**（加入 `PATH` 或设置 `FFMPEG_PATH` / `FFPROBE_PATH`）
```bash
pip install -r requirements.txt
```

### 2. 放置音频与重新锻造 2× 切片素材
1. 将与全片 `5299 帧 @ 24fps`（`220.79s`）对齐的 48kHz 立体声 WAV 音频放入 `source/audio.wav`。
2. 仓库为控制体积未提交可一键再生的中间 PNG 底板目录（`v2/*_assets/`），克隆后运行各切片锻造脚本即可在数秒内生成全部 2× 超采样底板与文字版：
   ```bash
   python v2/build_step2_assets.py
   python v2/build_chorus1_assets.py
   python v2/build_step3_assets.py
   python v2/build_step4_assets.py
   python v2/build_chorus2_assets.py
   python v2/build_outro_assets.py
   ```
3. 如需换上你自己的双人角色，按 `docs/AGENTS.md` 统一透明画布与脚底锚点 `[640, 1160]` 替换 `assets_norm/` 中对应 PNG 即可！

### 3. 串行渲染切片 & CRF 12 母带总装
```powershell
powershell -ExecutionPolicy Bypass -File v2\render_step2_v2.ps1
powershell -ExecutionPolicy Bypass -File v2\render_chorus1_v2.ps1
powershell -ExecutionPolicy Bypass -File v2\render_step3_v2.ps1
powershell -ExecutionPolicy Bypass -File v2\render_step4_v2.ps1
powershell -ExecutionPolicy Bypass -File v2\render_chorus2_v2.ps1
powershell -ExecutionPolicy Bypass -File v2\render_outro_v2.ps1
python v2/assemble_master_v2.py
```

### 4. 生成官方式 16:9 & 4:3 双版封面
```bash
python v2/make_cover_v2.py
python v2/make_cover_4x3_v2.py
```

---

## 版权与免责声明
- 本仓库代码、AE JSX 脚本、设计规范与 Skill 文档采用 [MIT License](LICENSE) 开源；`assets_norm/` 与 `showcase/` 中的 Claude 娘 / DeepSeek 娘示例立绘仅限二创学习与非商业交流。
- 原曲《チューリングラブ (Turing Love)》（ナナヲアカリ feat. Sou / 寺田てら）版权归原作者所有，本仓库**不含任何原曲音频与原 MV 视频文件**。
