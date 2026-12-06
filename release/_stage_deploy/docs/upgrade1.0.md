# Upgrade 1.0（第二轮改动）

> **状态：代码已合入工作区，功能尚未验证（未完成联调 / 未确认生产可用）。**  
> 相对第一阶段（登录、广场、播放、MediaMTX 基本推拉、管理端配流）之后的增量。  
> 日期记录：约 2026-11-28 ～ 2026-12-06。

---

## 1. 目标概览

| 主题 | 说明 |
|------|------|
| 账号自助 | 用户改展示名 / 密码 / 账号 / 头像；单点登录 |
| 推流权限 | `canPublish`、`publishIps`、每人一房、按 IP 过滤可选流 |
| 推流门禁 | MediaMTX HTTP 鉴权：IP + 32 位 `publishKey` |
| 房间在线 | 内存观看名单 + 心跳续期（懒清理） |
| 房间聊天 | 内存消息环 + 短轮询 2s |
| 人数上限 | 用户（含管理员）总数 ≤ 30 |

---

## 2. 用户与鉴权

### 2.1 单点登录

- 登录写入进程内会话表（`backend/app/sessions.py`，线程安全 map）。
- Access JWT 带 `jti`；同账号再登录覆盖，旧端请求返回 `401` / `40102`「账号已在其他设备登录」。
- 退出清除当前 `jti`。
- **未验证点**：多 worker / 重启后需重新登录；与旧无 `jti` token 不兼容。

### 2.2 自助资料 `PUT /api/auth/me`

- multipart：账号、展示名、密码（可选）、头像文件、推流 IP（可推流时）。
- 头像：≤ 1MB；存 `DATA_DIR/avatars/`；字段 `avatar` 为本机相对路径；缺省用 `/api/avatars/default.svg`。
- 新文件：`backend/app/avatars.py`；`main.py` mount `/api/avatars`。

### 2.3 用户字段增量（`users.json`）

| 字段 | 说明 |
|------|------|
| `avatar` | 自定义头像相对路径，可 `null` |
| `canPublish` | 是否允许推流 / 创建房间；admin 视为始终可推 |
| `publishIps` | 推流 IP 白名单（字符串列表） |
| `publishKey` | 32 位推流密钥；**不可手填**，仅「生成」接口写入 |

- 创建用户总数上限：**30**（`MAX_USERS`）。
- 管理员可在用户管理配置 `canPublish` / `publishIps` / 生成密钥。
- 可推流用户可在「编辑资料」改 `publishIps`、生成自己的 `publishKey`。

### 2.4 推流密钥接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/auth/me/publish-key` | 本人生成新密钥（旧密钥失效） |
| `POST` | `/api/users/{id}/publish-key` | 管理员代生成 |

生成实现：`backend/app/publish_key.py`（`secrets.token_hex(16)`）。

---

## 3. 房间 / 流权限

### 3.1 创建与管理

- 可推流用户可见「创建房间」；**每人只能创建一个**房间（`creatorUserId` 唯一约束）。
- 创建者可配置 / 删除自己的房间；管理员可管理全部。
- 列表项对管理者返回 `ingestUrl` / `streamKey` / `playPathPrefix`；并带回 `creatorUserId` 供前端判断「配置」按钮。

### 3.2 MediaMTX 路径列表

- `GET /api/streams/media-paths`：需推流权限。
- 管理员：全部 path。
- 非管理员：仅 **当前 RTMP publish** 且推流端 IP ∈ 本人 `publishIps` 的 path（联查 `rtmpconns` / `rtmp/conns`）。
- 无推流 IP 或未在推：列表可能为空。
- **未验证点**：不同 MediaMTX 版本 API 路径（`/v3/rtmpconns/list` vs `/v3/rtmp/conns/list`）兼容性。

相关：`backend/app/mediamtx.py`、`backend/app/permissions.py`。

---

## 4. MediaMTX 收流鉴权（第二轮重点，未验证）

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

- 仅 **publish** 走 HTTP 鉴权；HLS read 仍靠 Nginx HMAC。
- 生产须确认 `authHTTPAddress` 指向实际 FastAPI 监听地址。

### 4.2 鉴权接口

`POST /api/internal/mediamtx-auth`（`backend/app/routers/verify.py`）

- MediaMTX 回调；**只认 HTTP 状态码**（2xx 放行）。
- 规则：`action=publish` → 用 `password` / query `pass` 匹配 `publishKey` → 用户启用且可推流 → 客户端 `ip` ∈ `publishIps`。
- `publishIps` 为空或密钥未生成 → **拒绝推流**。

### 4.3 OBS 用法（约定）

| 项 | 值 |
|----|-----|
| 服务器 | `rtmp://<host>/live` |
| 串流密钥 | `<name>?pass=<32位publishKey>`，如 `movie?pass=...` |

### 4.4 部署检查清单（待验证）

- [ ] FastAPI 与 MediaMTX 均已重启且配置生效  
- [ ] `authHTTPAddress` 可达  
- [ ] 账号已填推流 IP + 已生成密钥  
- [ ] 正确密钥 + 正确 IP 可推  
- [ ] 错误密钥 / 错误 IP / 未授权用户被拒  
- [ ] 观众 HLS 播放不受 publish 鉴权影响  

---

## 5. 房间在线人数

- `backend/app/room_viewers.py`：`streamId → userId → {expiresAt, ...}`  
- TTL **60s**；进房（play / refresh）与发聊天会 `touch`。  
- `POST /api/streams/{id}/heartbeat`（需 playSession）；前端约 **30s** 一次。  
- **懒清理**：读列表 / touch 时删过期项；无退房接口。  
- 播放页展示观看者头像与 `userId`。  
- **未验证点**：重启丢在线；单进程假设。

---

## 6. 房间聊天

- `backend/app/room_chat.py`：每房环形队列最多 **100** 条；不落盘。  
- `GET /api/streams/{id}/chat?playSessionToken=&afterId=`  
- `POST /api/streams/{id}/chat`（text ≤ 500）  
- 前端短轮询 **2s**；发送成功本地立即插入。  
- **未验证点**：多端同步延迟、重启丢消息、压力下轮询量。

---

## 7. 前端改动摘要

| 位置 | 改动 |
|------|------|
| `AppTopBar.vue` | 编辑资料（头像/账号/展示名/密码/推流 IP/生成密钥） |
| `UserManageView.vue` | 推流开关、推流 IP、密钥列与生成 |
| `StreamPlazaView.vue` | 可推流者创建房间；本人/管理员配置；OBS 密钥提示 |
| `StreamPlayView.vue` | 观看者条、聊天框、心跳与聊天轮询 |
| `stores/user.js` | `canPublish` |
| `api/auth.js` / `users.js` / `streams.js` | 对应新接口 |

---

## 8. 新增 / 重点文件

```
backend/app/sessions.py
backend/app/avatars.py
backend/app/permissions.py
backend/app/publish_key.py
backend/app/room_viewers.py
backend/app/room_chat.py
data/avatars/default.svg
docs/upgrade1.0.md          ← 本文
```

配置同步：`deploy/mediamtx.yml`、`tools/mediamtx/mediamtx.yml`、`deploy/DEPLOY.md`（OBS / authHTTP 说明）。

---

## 9. 与第一阶段的关系 / 有意未做

- 第一阶段「推流突然结束」的播放侧处理：**仍未做**（仅备忘）。  
- 分辨率 / 帧率强制校验：**未做**。  
- 系统防火墙动态改规则：**未做**（用 MediaMTX HTTP 鉴权代替入口拒推）。  
- `docs/data.md` / `backend.md` / `frontend.md`：**尚未与第二轮字段、接口完全同步**（以代码与本文为准，后续补文档）。

---

## 10. 建议验证顺序

1. 登录 / 单点互踢 / 编辑资料与头像  
2. 管理员开推流权限 → 用户生成密钥、填 IP → OBS `name?pass=key` 推流  
3. 错误密钥与错误 IP 应失败  
4. 创建房间（第二间应失败）→ 配置流列表仅见本 IP 流  
5. 进房观看名单 + 停心跳约 60s 后消失  
6. 双端聊天 2s 内可见  
7. 观众播放（Nginx 验签）仍正常  

验证通过后，可在本文顶部将状态改为「已验证」，并补齐 `data.md` / `backend.md` / `frontend.md`。
