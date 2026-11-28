# 项目结构与功能约定

单机部署：Vue 前端 + Python 后端 + 流媒体；片源不落服务器。

| 文档 | 内容 |
|------|------|
| [data.md](./data.md) | 仅持久化表/字段/数据约束 |
| [backend.md](./backend.md) | 实现、环境变量、创建默认值、接口可见性、加密、API |
| [frontend.md](./frontend.md) | 页面、路由、调接口、UI、播放器 |

部署机地址与规格见下文 **§5.1**。

---

## 1. 技术栈

| 层 | 选型 |
|----|------|
| 前端 | Vue 3 + Vue Router；播放器 Video.js 或 hls.js；UI 红白简洁 + **平板/手机适配** → **frontend.md §1.1～§1.2** |
| 后端 | Python（FastAPI） |
| 流媒体 | MediaMTX / SRS 等（OBS → RTMP，观众 → HLS） |
| 反代 | Nginx（静态、`/api`、验签后 `/live`） |
| 数据 | JSON 文件，无数据库 → 见 **data.md §1** |

播放保护为 HMAC 签名 URL → 见 **backend.md §3.5**、**§3.7**。

---

## 2. 功能与权限（摘要）

| 能力 | 说明 |
|------|------|
| 登录 | 账号密码；JWT 4h；用户不可自助注册；管理员 IP 登录预留（`users.allowedIps`，见 **data.md §2**） |
| 广场 | 搜流名称 + 创建者；进播放须流密码 |
| 播放 | 独立页；流密码通过后签发签名 URL（**单次 10 分钟**）；登录/playSession 未过期则自动续签；全屏/音量/画质 |
| 用户管理 | 仅 admin；搜/建/改用户 |
| 流管理 | 仅 admin；创建空白流（**默认播放密码 123456**）、配置名称/推流链接/改密码（密码必填不可清空） |

页面路由、导航隐藏、各页交互与所用接口 → **frontend.md §1**、**§4**。  
角色与字段约束 → **data.md §2～§3**。  
接口明细 → **backend.md §4**。

---

## 3. 整体链路

```
OBS --RTMP+streamKey--> 流媒体
                           |
管理员配置 stream（ingestUrl / streamKey / playPathPrefix，如 `/live/movie` → HLS `/live/movie/index.m3u8`）
                           |
观众登录 → 广场 → 播放页输入流密码
                           |
后端校验密码 → 签发 playUrl(10min) + playSessionToken(4h)
                           |
                     前端定时 refresh（token 未过期则续 10min）
                           |
播放器 HLS ← Nginx 验签 ← /live/...
```

时序细节 → **frontend.md §6**。  
进房 / 刷新接口 → **backend.md §4.13～§4.14**。

---

## 4. 文档分工（避免重复）

| 主题 | 查阅 |
|------|------|
| 表结构与字段 | **data.md** |
| 环境变量、创建流默认值、接口字段可见性 | **backend.md §1**、**§1.1**、**§1.2** |
| 统一响应、错误码、全部 API | **backend.md §2**、**§4** |
| bcrypt / JWT / playSession / HMAC | **backend.md §3** |
| 前端凭证、HTTP、各页调接口 | **frontend.md §2～§4** |
| UI 风格与响应式 | **frontend.md §1.1～§1.2** |
| 部署机 IP / 规格 | **structure.md §5.1** |

---

## 5. 单机路径

```
https://domain/         Vue dist
https://domain/api/     FastAPI
https://domain/live/    HLS（验签）
rtmp://domain/live      推流（流媒体鉴权）
```

未绑域名时，用公网 IP 访问（端口按 Nginx / 流媒体实际开放为准），例如：

```
http(s)://47.112.142.86/          Vue dist
http(s)://47.112.142.86/api/      FastAPI
http(s)://47.112.142.86/live/     HLS（验签）
rtmp://47.112.142.86/live         推流
```

`PUBLIC_BASE_URL`、流配置里的 `ingestUrl` 等应与对外可达地址一致 → **backend.md §1**。  
数据目录文件列表 → **data.md §1**。

### 5.1 当前部署机（方案 B：OBS 在家，业务在云）

阿里云轻量应用服务器；片源不落盘，本机只跑前端静态、FastAPI、流媒体、Nginx。

| 项 | 值 |
|----|-----|
| 公网地址 | `47.112.142.86` |
| 私网地址 | `172.17.24.17` |
| vCPU | 2 |
| 内存 | 2 GiB |
| 系统盘 | 40 GiB |
| 公网流量 | 无固定流量（不另计流量费） |
| 峰值公网带宽 | 200 Mbps |
| 固定公网地址 | 1 × IPv4 |

SSH / 运维走公网 IP；同地域云产品内网互通可用私网 IP。规格变更或换机时同步改本表。

---

## 6. OBS 推流机

管理员在流配置中填写的字段对应 OBS（配置接口 → **backend.md §4.11**；字段含义 → **data.md §3**）：

| OBS 项 | 取自流配置 |
|--------|------------|
| 服务 | 自定义 |
| 服务器 | `ingestUrl`（如 `rtmp://domain/live`） |
| 串流密钥 | `streamKey`（与流媒体 publish 鉴权一致） |

### 电影场景编码建议

| 项 | 建议 |
|----|------|
| 分辨率 | 1080p（跟片源） |
| 帧率 | 跟片源（常 24/25/30），不必强行 60 |
| 视频码率 | 约 6000–10000 Kbps（上行留余量） |
| 关键帧 | 2s |
| 音频 | AAC 160–320 kbps，48 kHz 立体声 |
| 采集 | 窗口采集播放器优先 |

开播检查：OBS 推通 → HLS 可验签访问 → 用户登录 → 广场进房输播放密码 → 出画。

---

## 7. 安全底线（摘要）

完整说明 → **backend.md §3**；前端注意点 → **frontend.md §2**。

- 登录密码与流播放密码分离；仅存 bcrypt 哈希。  
- 观众接口不返回 `streamKey` / 播放密码明文。  
- 拉流靠 HMAC 签名 URL（**单次 10 分钟**）；观看中凭未过期登录 JWT + playSession **自动续签**。  
- 无法从协议禁止录屏或 10 分钟窗口内复制当前 `playUrl`。
