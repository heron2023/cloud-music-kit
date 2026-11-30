---
加载条件: 下载入口、刮削入口、识别入口需要查音源接口端点/返回键名/失效信号时加载。
核心主题: 网易云/QQ/酷狗/酷我/苹果/MusicBrainz 刮削接口 + gdstudio/咪咕/聚合补漏下载通道 + songfinder.tech 指纹 API 的端点、参数、返回键、失效信号。
命中标签: [音源, API, 接口, 返回键, 失效, 网易云, 咪咕, songfinder]
不回答: 不教具体选歌策略（见 workflows.md）；不匹配算法（见 scrape-rules.md）。
---

# 音源 / 刮削接口契约

所有接口已实测；标注「失效」的不要重试，直接走替代通道。用 `urllib.request` + UA + 对应 Referer；不要用 requests 的隐式编码。

## 一、网易云（元数据主力，无需登录）

| 用途 | 端点 | 关键点 |
|---|---|---|
| 歌单曲目 | `POST music.163.com/api/v3/playlist/detail` | `playlist.trackIds[].id` → 再批量 detail |
| 歌曲详情 | `POST /api/v3/song/detail`，body `c=[{"id":N}]` | 封面 `al.picUrl`，拼 `?param=1200y1200` 取大图 |
| 歌词 | `GET /api/song/lyric?id=N&lv=1` | `lrc.lyric`，翻译在 `tlyric.lyric` |
| 搜索 | `POST /api/search/get`，`s=关键词&type=1&limit=100&offset=N` | **歌曲在 `result.songs[]`，用 `artists` 键不是 `ar`**；时长 `duration`（毫秒），**不返回封面 URL**（须再走 detail） |
| 歌手热门 | `GET /api/artist/top/song?id={artistId}` | `songs[]` |
| 歌手专辑 | `GET /api/artist/albums/{artistId}?limit=40&offset=N` | `hotAlbums[]` |
| 专辑曲目 | `GET /api/v1/album/{id}` | `songs[]`（注意 `api/v3/album` 与 `/api/album` 已封，要登录 code -462） |

**失效接口（不要再试）**：`/api/discovery/simiArtist`、`/api/song/similar`、`/api/discovery/simiSong`、`/api/discovery/recommend/resource`（都需登录）；weapi 加密接口。

**脏数据**：网易云搬运条目会给欧美歌手挂中文歌（Westlife《平凡之路》）→ 过滤规则「歌手名纯拉丁 + 曲名含中文 → 剔除」。热门华语拼盘专辑（"热门华语113/168/266"）只有 128k → 换歌。

**自己封装适配器时的返回键约定**：把各音源统一成 `search()`/`detail()` → dict 用 `sid`/`title`/`artist`/`album`/`cover`/`year`，**不要**混用 `id`/`name`/`artists`（混用曾导致刮削全报 `'id'` KeyError）。下载封面时用 `urllib.request` + UA 自己抓，别依赖会返回 2 字节的 `fetch_image()`。

## 二、QQ 音乐

- **老搜索 `c.y.qq.com/soso/fcgi-bin/client_search_cp` 已 500 废弃**。
- 新搜索：`POST u.y.qq.com/cgi-bin/musicu.fcg`，module `music.search.SearchCgiService` / method `DoSearchForQQMusicDesktop`，param 含 `query/page_num/num_per_page/search_type=0/grp=1`。返回 `mid`/`id`/`interval`/`album`。
- 取链：`POST u.y.qq.com/cgi-bin/musicu.fcg`，module `vkey.GetVkeyServer` / method `CgiGetVkey`，param `guid`(10位数字)/`songmid[]`/`songtype:[0]`/`uin:"0"`/`loginflag:1`/`platform:"20"` → `data.sip[0] + midurlinfo[0].purl`。`purl` 为空 + `errtype=104003` = 付费锁；非空通常是 `C400{mid}.m4a`（~128k）。
- 歌词：`GET c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg?songmid={mid}&format=json&nobase64=1&g_tk=5381`（Referer y.qq.com/portal/player.html）。
- 封面：`https://y.qq.com/music/photo_new/T002R800x800M000{albumMid}.jpg`。

## 三、酷狗 / 酷我 / 苹果

- **酷狗**：搜索 `songsearch.kugou.com/song_search_v2`；直链 `trackercdn.kugou.com/i/v2/?key=md5(hash+"kgcloudv2")&hash=..&br=hq`；歌词 `krcs.kugou.com/search` → `lyrics.kugou.com/download`（base64）。
- **酷我**：搜索 `search.kuwo.cn/r.s`（**返回 HTML 实体需反转义**）；320k `mobi.kuwo.cn/mobi.s?type=convert_url_with_sign&br=320kmp3`；封面 `artistpicserver.kuwo.cn/pic.web?...&type=rid_pic&rid={rid}`。
- **苹果 iTunes（封面最优质）**：`itunes.apple.com/search?media=music&entity=song`；`artworkUrl100` 把 `100x100bb` 换成 `3000x3000bb` 得 3000px 封面。

## 四、MusicBrainz + Cover Art Archive

`musicbrainz.org/ws/2/recording/?query=&fmt=json`（**需 UA，限速 1/s**）+ `coverartarchive.org/release/{id}/front-1200`。用于兜底，中文歌覆盖差。

## 五、下载通道（按优先级）

1. **gdstudio 聚合**：`GET https://music-api.gdstudio.xyz/api.php?types=url&source=netease&id={id}&br=999`（br=999 自动最高可用；URL 结尾 `.flac`/`.mp3` 判格式；UA 带 QQ音乐/73222）。限流约 50 次/5 分钟，超了 503 Cloudflare → 降并发+重试。
2. **咪咕（go-music-dl 项目里唯一高质量源）**：搜索 id 形如 `6009...|2|SQ`（或 HQ/ZQ），SQ 档真 FLAC 16bit/44kHz，HQ/ZQ 为 320k MP3。经 `go-music-dl` 的隐藏 `music-dl search-server`（JSON 搜索）+ Web `POST /music/download?id=&source=migu&save_local=1&quality=SQ`（须带 `X-Requested-With: XMLHttpRequest` + `Origin: http://localhost:PORT`）。**服务端进程必须在无沙箱模式启动**，否则国内域名被拦。
3. **补漏聚合**：`music.90svip.cn` form 表单 POST（`application/x-www-form-urlencoded`，字段 `input/filter/type/page`，`type` ∈ kugou/kuwo/qq/netease）→ 返回 `url` 形如 `api.php?get=url&...`，GET 得 320k 流。注意：**该站 2026-10 起部分页面改 HTML，JSON form 通道可能失效**，失效时转QQ vkey。
4. 其他曾有效：6sing(+66)、gequhai(+4)（320k）。都失败才判不可得。

## 六、在线指纹识别（songfinder.tech）

- `POST https://api.songfinder.tech/api/identify/upload`，multipart 字段 `file`，免登录免费。返回 `{success, title/song_title, artist/artist_name, album, cover_art, youtube_id, lyrics}`。
- **API 实际限 25MB**（网页宣传 60MB 不准）→ 全曲转 MP3 320k ~10MB（lameenc）或截中段 90s 单声道 22050Hz ~4MB。
- **必须分段投票**：60s×3 段 @20/50/80%，3/3 一致才采信；再用网易云搜索按时长 ±5s 交叉验证、指定专辑名过滤 + 歌手硬过滤。
- 失效：`nafy.ai` 需登录（401）；AcoustID 中文歌无元数据（Picard key `v8pQ6oyB` 可用但无曲名）。
