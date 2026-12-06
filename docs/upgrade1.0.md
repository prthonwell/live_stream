# Upgrade 1.0（第二轮改动）

> **状态：第二批改动已基本验证完毕（本地联调 + 远端推流鉴权场景已跑通）。**  
> 相对第一阶段（登录、广场、播放、MediaMTX 基本推拉、管理端配流）之后的增量。  
> 日期记录：约 2026-11-28 ～ 2026-12-06。

---

## 1. 目标概览

| 主题 | 说明 |
|------|------|
| 账号自助 | 用户改展示名 / 密码 / 账号 / 头像；单点登录；头像菜单编辑 / 退出 |
| 推流权限 | `canPublish`、**仅 1 个** `publishIps`、每人一房、按 IP 过滤可选流 |
| 推流门禁 | MediaMTX HTTP 鉴权：IP + 32 位 `publishKey` |
| 进房体验 | 广场弹窗输播放密码；房间展示房主头像 / 展示名；刷新画面 |
| 房间在线 | 内存观看名单（头像 + 展示名）+ 心跳续期 |
| 房间聊天 | 内存消息环 + 短轮询 2s |
| 管理端 | 用户管理；**房间管理**；**连接流**（MTX 路径 + RTMP 连接） |
| 使用文档 | 站内 Markdown 文档（markdown-it + DOMPurify） |
| 人数上限 | 用户（含管理员）总数 ≤ 30 |

---

## 2. 用户与鉴权

### 2.1 单点登录

- 登录写入进程内会话表（`backend/app/sessions.py`，线程安全 map）。
- Access JWT 带 `jti`；同账号再登录覆盖，旧端请求返回 `401` / `40102`「账号已在其他设备登录」。
- 退出清除当前 `jti`。
- **注意**：多 worker / 进程重启后需重新登录；旧无 `jti` token 不兼容。

### 2.2 自助资料 `PUT /api/auth/me`

- multipart：账号、展示名、密码（可选）、头像文件、推流 IP（可推流时）。
- 头像：≤ 1MB；存 `DATA_DIR/avatars/`；字段 `avatar` 为本机相对路径；缺省用 `/api/avatars/default.svg`。
- 顶栏头像打开菜单：编辑资料 / 退出登录。
- 新文件：`backend/app/avatars.py`；`main.py` mount `/api/avatars`。

### 2.3 用户字段增量（`users.json`）

| 字段 | 说明 |
|------|------|
| `avatar` | 自定义头像相对路径，可 `null` |
| `canPublish` | 是否允许推流 / 创建房间；admin 视为始终可推 |
| `publishIps` | 推流 IP 白名单；**最多 1 个**（精确字符串匹配） |
| `publishKey` | 32 位推流密钥；**不可手填**，仅「生成」接口写入 |

- 创建用户总数上限：**30**（`MAX_USERS`）。
- 管理员可在用户管理配置 `canPublish` / `publishIps` / 生成密钥。
- 可推流用户可在「编辑资料」改推流 IP、生成自己的 `publishKey`（资料页不再单独「复制密钥」）。

### 2.4 推流密钥接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/auth/me/publish-key` | 本人生成新密钥（旧密钥失效） |
| `POST` | `/api/users/{id}/publish-key` | 管理员代生成 |

生成实现：`backend/app/publish_key.py`（`secrets.token_hex(16)`）。

### 2.5 推流 IP 填写约定（已验证踩坑）

- 鉴权比对的是 MediaMTX 回调里的客户端 `ip`，**必须与资料中登记的完全一致**。
- OBS 连远端服务器时多数走 **IPv4**；若资料只填 IPv6（如 `2409:…`）而对端看到的是 `120.x.x.x`，会 **403 立刻踢下线**（密钥正确也不行）。
- 查公网 IPv4 可用：<https://ipv4.icanhazip.com>；或以管理员「连接流」中 RTMP 远端 IP 为准。
- 本机推本机 MTX：登记 `127.0.0.1`（资料页「一键填本机」）。
- 用户手册：`frontend/src/docs/obs-publish.md`。

---

## 3. 房间 / 流

### 3.1 创建与管理

- 可推流用户可见「创建房间」；**每人只能创建一个**房间（`creatorUserId` 唯一约束）。
- 创建者可配置 / 删除自己的房间；管理员可管理全部。
- 列表 / 播放信息带回房主公开信息：`creatorUserId`、`creatorName`、`creatorAvatarUrl`（按当前用户资料实时解析）。
- 管理者列表项另含：`ingestUrl` / `streamKey`（UI 称「推流名称」）/ `playPathPrefix`；列表含 `viewerCount`。

### 3.2 广场进房（弹窗密码）

- 点击房间 → **广场弹窗**输入播放密码 → `POST /api/streams/{id}/play` 成功后写入 `sessionStorage` 再进播放页。
- 播放页**不再**单独展示输密码表单；无有效 playSession 则退回广场。
- 退出房间清会话并回广场。

### 3.3 MediaMTX 路径列表

- `GET /api/streams/media-paths`：需推流权限。
- 管理员：全部 path。
- 非管理员：仅 **当前 RTMP publish** 且推流端 IP ∈ 本人 `publishIps` 的 path。
- 兼容 MediaMTX RTMP 连接列表：`/v3/rtmpconns/list` 与 `/v3/rtmp/conns/list`。

相关：`backend/app/mediamtx.py`、`backend/app/permissions.py`。

### 3.4 房间配置与 OBS 串流密钥

- UI 字段「推流名称」对应存储字段 `streamKey`（路径名，如 `movie`），**不是**鉴权密钥。
- 房间配置提供 **「复制 OBS 串流密钥」**：复制 `推流名称?pass=当前账号publishKey`；无密钥时会先尝试生成。
- 用户平时不必手抄密钥；重新生成密钥后需再复制一次。

### 3.5 播放与刷新画面

- 播放地址由后端签发：`{PUBLIC_BASE_URL}{playPathPrefix}/index.m3u8?exp=&sig=`。
- 生产：`PUBLIC_BASE_URL` 为站点公网源；Nginx 验签后反代 MTX。
- 本地 Vite：可将 `PUBLIC_BASE_URL` 置空（同源相对 `/live/...`），`vite` 将 `/live` 代理到 MTX `:8888`。
- 播放页「刷新画面」：续签 playSession 并强制重建 hls.js，用于卡顿 / 黑屏恢复。

---

## 4. MediaMTX 收流鉴权（已验证）

### 4.1 配置

`deploy/mediamtx.yml` / `tools/mediamtx/mediamtx.yml`：

```yaml
authMethod: http
authHTTPAddress: http://127.0.0.1:8000/api/internal/mediamtx-auth
authHTTPExclude:
  - action: api
  - action: metrics
  - action: pprof
  - action: read
  - action: playback
```

- 仅 **publish** 走 HTTP 鉴权；HLS read 仍靠 Nginx HMAC（本地 Vite 直连 MTX 时通常不验签）。
- 生产须确认 `authHTTPAddress` 指向实际 FastAPI 监听地址。
- MediaMTX **v1.11.3** 使用 `hlsAllowOrigin: '*'`（不是 `hlsAllowOrigins`）。

### 4.2 鉴权接口

`POST /api/internal/mediamtx-auth`（`backend/app/routers/verify.py`）

- MediaMTX 回调；**只认 HTTP 状态码**（2xx 放行）。
- 规则：`action=publish` → 用 `password` / query `pass` 匹配 `publishKey` → 用户启用且可推流 → 客户端 `ip` ∈ `publishIps`。
- `publishIps` 为空或密钥未生成 → **拒绝推流**。

### 4.3 OBS 用法

| 项 | 值 |
|----|-----|
| 服务器 | 管理员提供的 `rtmp://<host>/live` |
| 串流密钥 | 房间配置一键复制：`<name>?pass=<32位publishKey>` |

### 4.4 验证结论（摘要）

- [x] 正确密钥 + 正确 **IPv4** 可推（鉴权 200）  
- [x] 密钥正确但 IP 为 IPv6、实际出口为 IPv4 → 403  
- [x] `publishIps` 为空 → 403 / RTMP idle、无 path  
- [x] 观众 HLS 播放不受 publish 鉴权影响（read 排除）  

---

## 5. 房间在线人数

- `backend/app/room_viewers.py`：`streamId → userId → {expiresAt, displayName, avatarUrl, ...}`  
- TTL **60s**；进房（play / refresh）与发聊天会 `touch`。  
- `POST /api/streams/{id}/heartbeat`（需 playSession）；前端约 **30s** 一次。  
- **懒清理**：读列表 / touch 时删过期项；无退房接口。  
- 播放页展示观看者：**头像 + 展示名**（不强调用户 id）。  
- **注意**：重启丢在线；单进程内存表。

---

## 6. 房间聊天

- `backend/app/room_chat.py`：每房环形队列最多 **100** 条；不落盘。  
- `GET /api/streams/{id}/chat?playSessionToken=&afterId=`  
- `POST /api/streams/{id}/chat`（text ≤ 500）  
- 前端短轮询 **2s**；发送成功本地立即插入。  
- **注意**：重启丢消息；多端约 2s 内可见。

---

## 7. 管理端增量页面

| 路由 | 说明 |
|------|------|
| `/users` | 用户管理（既有） |
| `/admin/rooms` | 全部房间：房主、绑定路径、在线人数、启停 / 配置 / 删除 |
| `/admin/media` | 连接流：MediaMTX paths + RTMP 连接（含 idle）；默认可自动刷新 |

- `GET /api/streams/rtmp-conns`：**仅管理员**，列出全部 RTMP 连接（排查鉴权失败时常用）。

---

## 8. 前端改动摘要

| 位置 | 改动 |
|------|------|
| `AppTopBar.vue` | 导航（广场 / 用户 / 房间 / 连接流 / 文档）；头像菜单；资料（推流 IP、一键填本机、生成密钥） |
| `UserManageView.vue` | 推流开关、推流 IP、密钥列与生成 |
| `StreamPlazaView.vue` | 房主头像名；进房密码弹窗；配置；复制 OBS 串流密钥 |
| `StreamPlayView.vue` | 房主信息；观看者；聊天；刷新画面；会话进房 |
| `AdminRoomsView.vue` | 管理员房间管理 |
| `AdminMediaView.vue` | 管理员连接流 |
| `HelpDocsView.vue` | 站内文档（`frontend/src/docs/*.md`） |
| `Player.vue` | `reload` / `defineExpose` |
| `stores/user.js` | `canPublish` |
| `api/*` | 对应新接口；`listRtmpConns` |

用户向文档（站内）：

- `getting-started.md` / `watch-and-chat.md` / `obs-publish.md`

---

## 9. 新增 / 重点文件

```
backend/app/sessions.py
backend/app/avatars.py
backend/app/permissions.py
backend/app/publish_key.py
backend/app/room_viewers.py
backend/app/room_chat.py
backend/app/mediamtx.py          # paths + rtmp conns
frontend/src/views/AdminRoomsView.vue
frontend/src/views/AdminMediaView.vue
frontend/src/views/HelpDocsView.vue
frontend/src/docs/*.md
data/avatars/default.svg
docs/upgrade1.0.md               ← 本文
```

配置同步：`deploy/mediamtx.yml`、`tools/mediamtx/mediamtx.yml`、`deploy/DEPLOY.md`、`deploy/env.production.example`。

---

## 10. 与第一阶段的关系 / 有意未做

- 第一阶段「推流突然结束」的播放侧处理：**仍未做**（仅备忘）。  
- 分辨率 / 帧率强制校验：**未做**。  
- 系统防火墙动态改规则：**未做**（用 MediaMTX HTTP 鉴权代替入口拒推）。  
- `docs/data.md` / `backend.md` / `frontend.md`：仍可能未与第二轮字段完全同步（以代码与本文、站内用户文档为准）。

---

## 11. 验证顺序（已跑通项可勾）

1. [x] 登录 / 单点互踢 / 编辑资料与头像  
2. [x] 推流权限 → 生成密钥、填 **IPv4** → OBS `name?pass=key` 推流  
3. [x] 错误 IP（含误填 IPv6）/ 空白名单失败；正确 IPv4 成功  
4. [x] 创建房间（第二间失败）→ 配置绑定流 → 复制 OBS 串流密钥  
5. [x] 广场弹窗进房；房主头像名；观看名单；聊天  
6. [x] 刷新画面；管理员房间 / 连接流页  
7. [x] 观众播放（签名 playUrl / 本地相对 `/live`）  

后续若有行为变更，请在本文件追加小节并更新日期。
