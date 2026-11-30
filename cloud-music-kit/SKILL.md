---
name: cloud-music-kit
description: 本地无损音乐库的批量入库与整理工具箱。用于四类任务：①按歌单/单曲批量下载无损音乐（FLAC 优先）；②基于已有曲库口味推荐新歌并下载；③给已下载的无标签音频刮削元数据/封面/歌词并按「歌手/专辑」重组；④对没有曲名的音轨用在线音频指纹识别后刮削归档。触发词：下载歌单、下歌、推荐歌单、再推荐N首、刮削音乐库、打标签、整理音乐文件夹、识别无名歌曲、音频指纹识曲。不用于：在线播放/串流、付费或 DRM 绕过、NAS 部署、已有曲库的单曲日常增删改。语言：中文。
version: 1.0.1
author: YuanSong
display_name: 云音乐工具箱
display_name_en: Cloud Music Kit
description_zh: 本地无损音乐库的批量入库与整理工具箱，覆盖歌单下载、口味推荐、元数据刮削重组与无曲名音轨在线识别归档；无损优先、删除先 dry-run、指纹分段投票交叉验证。
description_en: "A local FLAC-first music library toolkit covering playlist downloads, taste-based recommendations, metadata scraping and artist/album restructuring, and online fingerprint identification of untitled tracks."
agent_created: true
slug: cloud-music-kit-yuansong
displayName: 云音乐工具箱
summary: 本地无损音乐库的批量入库与整理工具箱，含下载、推荐、刮削、识曲四入口。
license: MIT
category: 效率工具
platforms: WorkBuddy
---

# 云音乐工具箱（cloud-music-kit）

把散落在工作目录里的下载/刮削/识别脚本链，固化为一套可复现的本地音乐库工作流。四个入口共享同一批音源接口、刮削器、目录规范与踩坑规则；产出统一为 `{库根}/{歌手}/{专辑}/{歌曲名} - {歌手}.{flac|mp3}`，配 `.lrc`、`cover.jpg`、`artist.jpg`。

## 核心纪律（先读，违反即返工）

1. **无损优先**：FLAC > 320k MP3 > 128k。魔数校验 `fLaC` / `ID3` / `ftyp`；时长不足 100s 或 128k 判为试听片段/低码率，拒绝入库。
2. **删除必须先 dry-run**：任何删除/替换/清理，先打印「完整路径清单 + 数量 + 判定依据」等用户确认；脚本默认 dry-run，加 `--apply` 才落盘。禁止在未打印的 `os.walk` 里 `os.remove`。
3. **计数以文件系统为准**：脚本报的 success 数会因同名覆盖虚高，最终数量一律扫描磁盘音频文件得出。
4. **交叉验证才采信**：指纹识别必须分段投票 3/3 一致 + 网易云时长 ±5s；时长匹配必须次优差 ≥2s。单一结果不自动归档。
5. **不可得要如实报**：付费（errtype=104003）、无版权（noCopyrightRcmd）、确实无库的曲目，入 `_待确认/` 并报告，不静默丢弃、不尝试破解。

## 路由（先判入口，再加载对应参考）

按用户说法判入口；一句里含多入口时按 `下载/识别 → 刮削 → 校验 → 封面瘦身` 顺序串联。

| 用户意图信号 | 入口 | 必读参考（用前先 load） |
|---|---|---|
| 下载歌单 / 下歌 / 批量下载 / 补漏 / 无损 | ① 下载 | `references/sources-api.md` + `references/workflows.md#下载` |
| 推荐歌单 / 再推荐N首 / 按口味扩库 / 节奏强不吵 | ② 推荐 | `references/workflows.md#推荐` + `references/scrape-rules.md`（配额/硬门槛） |
| 刮削 / 打标签 / 整理音乐文件夹 / 按歌手专辑重组 / 整轨切分 | ③ 刮削 | `references/scrape-rules.md` + `references/workflows.md#刮削` |
| 无名歌曲 / 音频指纹识曲 / 听不出是什么歌 / 整轨识别 | ④ 识别 | `references/scrape-rules.md#识别` + `references/workflows.md#识别` |
| 任何涉及删除/覆盖/清理/瘦身 | 收尾门禁 | `references/known-pitfalls.md`（先读再动手） |

**易混淆消歧**：「整理文件夹」若指给无标签音频打标重组→入口③，不是通用文件搬运；「再来几首类似的」若要下载入库→入口②，不是纯聊天推荐；「下几首歌」若要求无损+归档→入口①，不是随手找链接。拿不准就问一句，不猜着硬跑。

## Workflow（通用主流程，各入口细节见 workflows.md）

1. **预检**：确认参数（库根目录 / 歌单链接或源目录 / 数量 / 命名）、隔离 Python 与依赖（mutagen/Pillow/numpy/soundfile/lameenc）、磁盘余量、目标目录是否被播放器占用。缺项一次问齐。
2. **判入口**：按上表路由，加载对应参考文件；涉及删除先读 known-pitfalls。
3. **跑脚本链**：按入口 SOP 逐步执行，每步留产物（清单/特征/状态 JSON）；失败曲目入 `_待确认/`，不中断全局。
4. **校验**：跑 `scripts/verify.py` 核对魔数、标签完整率、封面规格、库间查重、实际文件数。
5. **收尾**：封面瘦身（`scripts/cover_tool.py`）、空目录清理（`scripts/cleanup.py`，dry-run 优先）、生成 HTML 报告。
6. **回执**：把实际下载/刮削数量与抽查结果回报用户。

## Clarification Protocol

- **一次性问齐**：缺多个独立配置项（库路径 / 歌单或源 / 数量 / 风格语言配额 / 音质）时一次问完，避免逐项打断。
- **选项式**：推荐入口的风格配比、替换策略、语言配额给 2–4 个选项让用户拍板。
- **关键假设确认**：删除/覆盖/批量换歌前，复述「即将对 `<库路径>` 删 N 个文件、下 M 首替换」并列出清单，等确认。
- **不足 2 轮澄清**：同一意图最多澄清 2 轮，第 3 轮起用默认假设继续并声明「基于假设 X」。

## Failure Handling（四状态 + 双层错误）

状态：Not started=预检失败说明障碍与替代路径；In progress=读产物 JSON 续跑；Partial success=说清完成哪几步、缺口在哪、从哪续，禁止只报喜；Failed safely=产物完好，交代终止原因与重启方式。

- **进程级错误**（退出码 / stderr / 网络超时）：gdstudio 约 50 次/5 分钟限流→降并发到 2 + 指数退避重试 ≤2 次仍败则换音源；503 Cloudflare 同理。
- **业务级错误**（错误码表，见下表）：每条按「原因→下一步动作→替代渠道」处理，写动作不写解释。

| 错误信号 | 原因 | 下一步（动作） | 替代渠道 |
|---|---|---|---|
| errtype=104003 / noCopyrightRcmd | 付费/无版权 | 标记不可得并记录 | 同曲不同歌手/专辑版；咪咕 SQ |
| 魔数不符 / 128k / <100s | 试听片段/拼盘 | 拒绝入库 | br=999 无损源或换同歌手其他歌 |
| `[Errno 13] Permission denied` 但 ACL 正常 | 沙箱备份写满 C 盘 | 查 C 盘余量、清 modify_backup 内容（保留会话目录） | 沙箱旁路跑剩余项 |
| `SAFE_DELETE_BULK_CONFIRM_REQUIRED` | 单轮删满 50 文件 | 停手，改 `find -mindepth 1 -delete` 或移临时目录一次性 rmtree | 只移动到回收区待人工确认 |
| 指纹 3 段投票不一致 / 时长差 >5s | 开头失配片段/错标合辑 | 判「待人工确认」不归档 | 全曲 MP3 重识 + 指定专辑名过滤 + 歌手硬过滤 |
| 目标文件删不掉 | 播放器（foobar2000）占用句柄 | 不强行删，提示切歌后再处理 | 跳过该曲 |

**拒绝类 fail-with-direction**：付费/DRM 明确不支持，说明应用同曲替代版或如实报缺，不尝试绕过。

## Validation（完成前必查）

- 预检通过，每步产物 JSON 存在。
- 魔数校验通过；标签完整率、封面 ≤1400px 且每专辑仅 `cover.jpg`、每歌手仅 `artist.jpg`。
- 库间查重 0 重复（按「歌名 - 歌手」文件名比对，不是搜索字符串）。
- 实际文件数 = 目标数（以磁盘扫描为准）。
- 失败项已在 `_待确认/` 且报告如实列出。
- 删除动作全程 dry-run 可追溯。

## 资源索引

- `scripts/verify.py` — 库校验：魔数/标签/封面/歌词/查重/实数统计，输出报告。
- `scripts/precheck.py` — 环境预检：依赖、磁盘、目标路径占用。
- `scripts/cover_tool.py` — 封面瘦身：缩 1400px/q88、清副本，默认 dry-run。
- `scripts/cleanup.py` — 空目录/残留清理，默认 dry-run，GATE 门禁。
- `scripts/fetch_audio.py` — 下载骨架：gdstudio br=999 + 多源接力 + 断点续传（需按目标源补 URL）。
- `scripts/split_cue.py` — 整轨切分：解析 CUE（UTF-8/GBK/UTF-16），按 block_align 字节切片、默认 INDEX 00 去预间隙，重建 RIFF 头，支持 --dry-run。
- `scripts/identify.py` — 指纹识别骨架：songfinder.tech 分段投票 + 时长交叉验证。
- `scripts/features.py` — 音频特征：纯 numpy BPM/质心/平坦度/响度 + 硬门槛筛选。
- `references/sources-api.md` — 音源与刮削接口契约、返回键名、失效信号。
- `references/workflows.md` — 四入口分步 SOP、配额与阈值。
- `references/scrape-rules.md` — 匹配规则、强过滤、脏数据、指纹投票。
- `references/known-pitfalls.md` — NEVER 清单（删除/沙箱/C盘/GBK/占用/误判）。
