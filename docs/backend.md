# 后端实现说明（Python / FastAPI）

数据模型见 [data.md](./data.md)，功能总览见 [structure.md](./structure.md)，前端见 [frontend.md](./frontend.md)。

## 1. 实现概要

| 项 | 约定 |
|----|------|
| 框架 | FastAPI + Uvicorn |
| 持久化 | `DATA_DIR` 下 JSON（原子写：tmp + rename） |
| 鉴权 | `Authorization: Bearer <JWT>`；过期 **14400s（4h）** |
| 密码 | **bcrypt** 哈希入库；接口只收明文、永不回传哈希 |
| 播放 URL | **HMAC-SHA256** 签名；Nginx/流媒体验签 |
| 部署 | 本机端口，Nginx 反代 `/api` |

建议目录：

```
backend/
  app/
    main.py
    config.py          # 环境变量
    deps.py            # 当前用户、require_admin
    crypto/            # 密码、JWT、HMAC、playSession
    store/             # users.json / streams.json 读写
    routers/
      auth.py
      users.py
      streams.py
      health.py
  requirements.txt
```

环境变量：

| 变量 | 用途 |
|------|------|
| `JWT_SECRET` | 登录 JWT、playSessionToken |
| `PLAY_URL_SECRET` | 播放 URL HMAC |
| `DATA_DIR` | 数据目录，默认 `./data` |
| `PLAY_URL_TTL_SEC` | 默认 `600`（签名 URL **10 分钟**） |
| `PLAY_URL_REFRESH_AFTER_SEC` | 默认 `480`（到期前约 2 分钟自动续签） |
| `PLAY_SESSION_TTL_SEC` | 默认 `14400`（**4h**，与登录 JWT 对齐，覆盖整场观看续签） |
| `PUBLIC_BASE_URL` | 拼绝对 `playUrl`，如 `https://domain.com` |
| `DEFAULT_STREAM_PLAY_PASSWORD` | 可选；创建流时默认播放密码明文，**默认 `123456`** |

上述环境变量与密钥一览以本节及 **§3.7** 为准（不在 data.md 重复）。

### 1.1 创建流时的默认写入（`POST /api/streams`）

管理员点「创建」时，后端插入一条记录（字段定义见 **data.md §3**）：

| 字段 | 默认值 |
|------|--------|
| `name` | 请求体传入，否则 `"未命名直播"` |
| `creatorUserId` / `creatorName` | 当前管理员 |
| `playPasswordHash` | bcrypt(`DEFAULT_STREAM_PLAY_PASSWORD`，默认明文 `123456`) |
| `ingestUrl` / `streamKey` / `playPathPrefix` | `null` |
| `enabled` | `true` |

响应**不回传**明文播放密码；管理员应在配置中尽快修改默认密码。  
**禁止**将 `playPasswordHash` 更新为空；`PUT` 传 `playPassword: ""` → `40001`。

### 1.2 接口字段可见性

| 字段 / 数据 | 广场列表（观众） | 播放相关接口 | 管理员流配置 |
|-------------|------------------|--------------|--------------|
| `id` `name` `creatorName` `enabled` 时间字段 | ✓ | ✓ | ✓ |
| `passwordHash` / `playPasswordHash` | ✗ | ✗ | ✗ |
| `ingestUrl` `streamKey` `playPathPrefix` `creatorUserId` | ✗ | ✗ | ✓ |
| 签名后的 `playUrl` / `playSessionToken` | ✗ | 流密码校验通过后 | 一般不需要；测播可走同一 play 接口 |

用户列表永不返回 `passwordHash`。`allowedIps` 仅出现在用户管理接口（admin）。搜索：`GET /users?q=` 匹配 username/displayName；`GET /streams?q=` 匹配 name/creatorName（后端内存过滤）。

---

## 2. 统一响应与错误码

成功：

```json
{ "code": 0, "message": "ok", "data": <对象或数组或null> }
```

| HTTP | code（建议） | 含义 |
|------|--------------|------|
| 200 | 0 | 成功 |
| 400 | 40000 | 参数错误 |
| 401 | 40100 | 未登录 / token 无效过期 |
| 401 | 40101 | 登录用户名或密码错误 |
| 403 | 40300 | 无权限（非 admin） |
| 403 | 40301 | 流播放密码错误 |
| 403 | 40302 | 流未配置播放路径等（不可播放） |
| 400 | 40001 | 试图清空流播放密码等非法参数 |
| 404 | 40400 | 资源不存在 |
| 409 | 40900 | 用户名冲突等 |

---

## 3. 加密与凭证（补充）

本系统涉及多层「加密/摘要/签名」，职责不同，**不要混用同一密钥**。

### 3.1 传输层

- 对外只提供 **HTTPS**（TLS 由 Nginx 终止）。
- 登录密码、流播放密码、推流配置均在 TLS 内传输；后端不负责应用层再加密一次请求体。

### 3.2 账号密码 / 流播放密码（bcrypt）

| 项 | 约定 |
|----|------|
| 算法 | bcrypt（如 `passlib.hash.bcrypt` 或 `bcrypt` 库） |
| cost | 建议 rounds **12** |
| 存储 | `users[].passwordHash`、`streams[].playPasswordHash` |
| 校验 | `bcrypt.checkpw(plain, hash)` |
| 响应 | **禁止**返回任何 `*Hash` 字段 |

登录密码与流播放密码是两套口令，分别哈希、分别校验。

### 3.3 登录 Token（JWT）

| 项 | 约定 |
|----|------|
| 算法 | **HS256** |
| 密钥 | `JWT_SECRET` |
| 有效期 | **4 小时**（`exp - iat = 14400`） |
| 载荷 | `sub`（userId）、`username`、`role`、`type": "access"` |

校验失败或过期 → HTTP 401 / `code: 40100`。

### 3.4 `playUrl` 与 `playSessionToken`（易混，先对齐含义）

流密码校验通过后，接口会**同时**返回这两个字段，职责不同：

| | `playUrl` | `playSessionToken` |
|--|-----------|-------------------|
| **是什么** | 带 `exp`+`sig` 的 **HLS 播放地址**（给播放器） | **进房凭证**（证明「这个用户已对本流输对过播放密码」） |
| **谁用** | 播放器 / Nginx 拉 m3u8、分片 | 仅前端调 `POST .../play/refresh` |
| **能不能拿去播** | 能（有效期内） | **不能**；播放器不要当 URL 用 |
| **有效期** | **约 10 分钟**（短，防链接被长期转发） | **约 4 小时**（长，避免每 10 分钟重输流密码） |
| **过期怎么办** | 用未过期的 `playSessionToken` + 登录 JWT 去 refresh，换一张新 `playUrl` | 过期后必须重新输入流播放密码（再调 `/play`） |
| **算法** | HMAC-SHA256 签 URL（§3.5） | JWT（或等价会话串），`type=play_session` |

关系一句话：

- **`playUrl`** = 门票上的「当场座位条」（短时、可直接进场看片）  
- **`playSessionToken`** = 「已检票证明」（不能当座位条，但可以去窗口换新的座位条）

`playSessionToken` 形态建议：JWT HS256，密钥同 `JWT_SECRET`，载荷含 `type: "play_session"`、`sub`（userId）、`streamId`、`exp`（约 4h）。**不能**代替登录 JWT，也**不能**当作拉流 URL。

续签条件：`Authorization: Bearer <登录JWT>` + body 里的 `playSessionToken` 都未过期 → 才发新的 10 分钟 `playUrl`。  
前端定时逻辑 → **frontend.md §4.3**。

### 3.5 播放地址 `playUrl` 的 HMAC 细节

| 项 | 约定 |
|----|------|
| 算法 | HMAC-SHA256 |
| 密钥 | `PLAY_URL_SECRET`（与 JWT 分离） |
| 待签字符串 | `GET\n{playPathPrefix}\n{exp}`（目录前缀，不含 `/index.m3u8`） |
| 播放入口 | `{playPathPrefix}/index.m3u8`（MediaMTX 风格） |
| `exp` | Unix 秒（UTC） |
| `sig` | 小写 hex |
| 默认 TTL | **600 秒（10 分钟）**；靠 §3.4 的 refresh **滚动换发**，不是把同一 URL 延寿 |

Python 签发示例：

```python
import hmac, hashlib, time
from urllib.parse import urlencode

def sign_play_url(path_prefix: str, secret: str, ttl: int, base: str) -> tuple[str, int]:
    prefix = path_prefix.rstrip("/")
    exp = int(time.time()) + ttl
    msg = f"GET\n{prefix}\n{exp}".encode()
    sig = hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()
    # MediaMTX 风格入口：{prefix}/index.m3u8
    path = f"{prefix}/index.m3u8"
    qs = urlencode({"exp": exp, "sig": sig})
    return f"{base.rstrip('/')}{path}?{qs}", exp
```

Nginx / 校验端：请求 path 必须落在该流的 `playPathPrefix` 目录下（`…/index.m3u8` 与同目录 ts/m4s/mp4），且 `exp` 未过期、`sig` 用恒定时间比较（`hmac.compare_digest`）通过。待签字符串仍为目录前缀（不含 `/index.m3u8`）。

### 3.6 推流密钥

- `streams[].streamKey` 明文存文件（仅管理员 API 可读），权限收紧文件属主。
- 真正的 RTMP publish 鉴权由流媒体配置；**不对观众接口暴露**。
- 不与 `PLAY_URL_SECRET` / 用户密码混用。

### 3.7 密钥一览

| 密钥 | 算法 | 用途 |
|------|------|------|
| 用户/流密码（用户输入） | bcrypt 存储 | 登录、进房 |
| `JWT_SECRET` | HS256 | access JWT、playSessionToken |
| `PLAY_URL_SECRET` | HMAC-SHA256 | `playUrl` 的 `sig` |
| TLS 证书 | TLS1.2+ | 传输加密 |
| `streamKey` | 明文配置 | OBS 推流鉴权（媒体层） |

---

## 4. 接口明细

除特别说明外，均需 Header：

```http
Authorization: Bearer <accessToken>
Content-Type: application/json
```

### 4.1 `POST /api/auth/login`

无需 Authorization。

**请求**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 登录名 |
| password | string | 是 | 明文密码（TLS 保护） |

**成功 `data`**

| 字段 | 类型 | 说明 |
|------|------|------|
| accessToken | string | JWT |
| tokenType | string | 固定 `"Bearer"` |
| expiresIn | number | `14400` |
| user | object | 见下表 |

`user`：

| 字段 | 类型 |
|------|------|
| id | string |
| username | string |
| displayName | string \| null |
| role | `"admin"` \| `"user"` |

**失败**：用户名不存在、密码错误、`enabled=false` → `401` / `40101`（文案统一「用户名或密码错误」）。

---

### 4.2 `GET /api/auth/me`

**请求**：无 query/body。

**成功 `data`**：同登录中的 `user` 对象。

---

### 4.3 `POST /api/auth/logout`

可选。服务端无状态 JWT 时可空操作；`data`: `null`。前端删除本地 token。

---

### 4.4 `GET /api/users`

权限：**admin**。

**Query**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| q | string | 否 | 匹配 username、displayName（子串，建议忽略大小写） |

**成功 `data`**：`UserPublic[]`

| 字段 | 类型 |
|------|------|
| id | string |
| username | string |
| displayName | string \| null |
| role | string |
| allowedIps | string[] |
| enabled | bool |
| createdAt | string |
| updatedAt | string |

登录 / `me` 的 `user` **可不返回** `allowedIps`（仅用户管理需要）。

---

### 4.5 `POST /api/users`

权限：**admin**。

**请求**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 唯一 |
| password | string | 是 | 明文，后端 bcrypt |
| displayName | string | 否 | |
| role | string | 否 | 默认 `"user"`；慎重允许建 admin |
| allowedIps | string[] | 否 | 默认 `[]`；管理员可填 IP/CIDR |
| enabled | bool | 否 | 默认 `true` |

**成功 `data`**：新建的 `UserPublic`。

**失败**：重名 → `409`。

---

### 4.6 `PUT /api/users/{id}`

权限：**admin**。

**路径**：`id` = 用户 id。

**请求**（均可选，按需更新）

| 字段 | 类型 | 说明 |
|------|------|------|
| password | string | 有则重哈希 |
| displayName | string | |
| role | string | |
| allowedIps | string[] | 覆盖该用户允许 IP 列表 |
| enabled | bool | |

**成功 `data`**：更新后的 `UserPublic`。

---

### 4.7 `DELETE /api/users/{id}`

权限：**admin**。可选实现；或文档约定只用 `enabled=false`。

**成功 `data`**：`null`。不可删除唯一 admin。

---

### 4.8 `GET /api/streams`

权限：已登录。

**Query**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| q | string | 否 | 同时搜 name、creatorName |

**成功 `data`**：数组。元素按角色裁剪：

**观众字段 `StreamListItem`**

| 字段 | 类型 |
|------|------|
| id | string |
| name | string |
| creatorName | string |
| enabled | bool |
| createdAt | string |
| updatedAt | string |

**管理员额外**（同列表或仅详情）：`ingestUrl`、`streamKey`、`playPathPrefix`、`creatorUserId`。

仅返回 `enabled=true` 给普通用户（可选）；管理员可看全部。

---

### 4.9 `POST /api/streams`

权限：**admin**。

**请求**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 否 | 默认 `"未命名直播"` |

**成功 `data`**：`StreamAdmin`（空白流：链接为空；**已设默认播放密码 `123456` 的哈希**；响应不含明文密码）。

`StreamAdmin`：

| 字段 | 类型 |
|------|------|
| id | string |
| name | string |
| creatorUserId | string |
| creatorName | string |
| ingestUrl | string \| null |
| streamKey | string \| null |
| playPathPrefix | string \| null |
| enabled | bool |
| createdAt | string |
| updatedAt | string |

---

### 4.10 `GET /api/streams/{id}`

权限：**admin**（配置弹窗）。普通用户勿用此接口拉密钥。

**成功 `data`**：`StreamAdmin`。

---

### 4.11 `PUT /api/streams/{id}`

权限：**admin**。

**请求**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 否 | |
| ingestUrl | string \| null | 否 | 推流服务器 URL |
| streamKey | string \| null | 否 | 串流密钥/流名 |
| playPathPrefix | string \| null | 否 | 如 `/live/movie`；实际播放入口为 `{prefix}/index.m3u8` |
| playPassword | string | 否 | 不传则保留原密码；传入则必须非空并更新哈希；**禁止**传 `""` 清空（→ 40001）。默认创建密码为 `123456` |
| enabled | bool | 否 | |

**成功 `data`**：`StreamAdmin`（无 hash、无 playPassword 明文）。

---

### 4.12 `DELETE /api/streams/{id}`

权限：**admin**。可选。`data`: `null`。

---

### 4.13 `POST /api/streams/{id}/play`

权限：已登录。校验流播放密码并签发播放信息。

**请求**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| playPassword | string | 是 | 流播放密码明文 |

**成功 `data`**：`PlayInfo`

| 字段 | 类型 | 说明 |
|------|------|------|
| streamId | string | |
| name | string | |
| protocol | string | `"hls"` |
| playUrl | string \| null | 已签名绝对 URL（**单次 10 分钟**） |
| expiresAt | string \| null | ISO8601 |
| expiresIn | number | 默认 **600** |
| refreshAfter | number | 默认 **480**（到点自动续签） |
| status | string | `live` \| `offline` \| `not_configured` |
| playSessionToken | string | 续签凭证（默认 4h） |

逻辑：

1. 流不存在 → 404  
2. 密码错误 → 403 / `40301`（流创建时必有默认密码，无「未设密码」分支）  
3. 无 `playPathPrefix` → 可返回 `status=not_configured`，`playUrl=null`（或 40302）  
4. 否则签发 HMAC `playUrl`（`PLAY_URL_TTL_SEC=600`）+ `playSessionToken`（4h）

---

### 4.14 `POST /api/streams/{id}/play/refresh`

权限：已登录 + 有效 playSession。

**请求**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| playSessionToken | string | 是 | 进房时下发 |

**成功 `data`**：同 `PlayInfo`（新的 10 分钟 `playUrl`；可轮换或沿用 `playSessionToken`）。

校验：

1. access JWT 有效（否则 401）  
2. `playSessionToken` 的 `sub` = 当前用户、`streamId` 一致、未过期（否则 403）  
3. 通过后重新 HMAC 签发 `expiresIn=600` 的 `playUrl`  

**不会**在 access / playSession 已过期时继续续签。

---

### 4.15 `GET /api/health`

无需登录。

**成功 `data`**

```json
{ "service": "up" }
```

---

## 5. 鉴权与存储实现提示

```text
get_current_user(token) -> User
require_admin(user)     -> User  # role != admin 则 40300
```

- 写 JSON：读全量 → 改内存 → 写 `.tmp` → `os.replace`；可选文件锁。  
- 用户不可自助注册；仅 admin 调用户写接口。  
- `enabled=false` 的用户禁止登录；普通用户列表是否过滤 `enabled=false` 的流由实现决定（建议观众只看见 `enabled=true`）。  
- 管理员 IP 预留：读对应用户的 `allowedIps`（见 **data.md §2**）；无独立角色表 / `admin_ips`。
