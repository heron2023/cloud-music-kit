# cloud-music-kit（云音乐工具箱）

本地无损音乐库的批量入库与整理工具箱，以 WorkBuddy `SKILL.md` 形式提供，适用于 Claude Code / Codex / WorkBuddy 等支持 SKILL.md 的 Agent。

## 能力

| 入口 | 说明 |
|---|---|
| 下载 | 按歌单/单曲批量下载，FLAC 无损优先，多音源接力与断点续传 |
| 推荐 | 基于已有曲库口味推荐新歌并下载入库 |
| 刮削 | 给无标签音频写元数据/封面/歌词，按「歌手/专辑」重组，支持 CUE 整轨切分 |
| 识别 | 对无曲名音轨用在线音频指纹分段投票 + 时长交叉验证后归档 |

## 安装

```bash
git clone https://github.com/heron2023/cloud-music-kit.git
cp -r cloud-music-kit ~/.workbuddy/skills/          # WorkBuddy
# 或 cp -r cloud-music-kit ~/.claude/skills/        # Claude Code
```

Python 依赖（建议隔离环境）：`mutagen`、`Pillow`、`numpy`、`soundfile`、`lameenc`。

## 目录结构

```
cloud-music-kit/
├── SKILL.md                    # 入口：路由、纪律、工作流、失败处理
├── references/
│   ├── sources-api.md          # 音源与刮削接口契约
│   ├── workflows.md            # 四入口分步 SOP
│   ├── scrape-rules.md         # 匹配、硬过滤、指纹投票规则
│   └── known-pitfalls.md       # NEVER 清单
└── scripts/
    ├── precheck.py             # 环境预检
    ├── fetch_audio.py          # 下载骨架
    ├── identify.py             # 指纹识别骨架
    ├── features.py             # 音频特征与筛选
    ├── split_cue.py            # CUE 整轨切分
    ├── verify.py               # 库校验报告
    ├── cover_tool.py           # 封面瘦身（默认 dry-run）
    └── cleanup.py              # 空目录/残留清理（默认 dry-run）
```

## 安全约定

- 无损优先：FLAC > 320k MP3 > 128k，试听片段/低码率拒绝入库。
- 删除必须先 dry-run，列出完整清单并确认，加 `--apply` 才落盘。
- 计数以磁盘扫描为准，不信任脚本回报的 success 数。
- 指纹识别需分段投票 3/3 一致 + 时长 ±5s 才采信。
- 付费/无版权曲目如实报不可得，入 `_待确认/`，不尝试绕过 DRM。

## License

MIT，见 [LICENSE](LICENSE)。
