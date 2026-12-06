# 数据结构设计（文件存储，无数据库）

本文件只描述**持久化形态与字段**。创建默认值、接口裁剪、环境变量、鉴权与签发 → **backend.md**；页面与展示 → **frontend.md**；总览 → **structure.md**。

逻辑表以服务器目录下 JSON 持久化（具体目录由后端 `DATA_DIR` 决定）。生产勿把含哈希的数据文件提交进公开仓库。

统一约定：

- 时间字段：ISO 8601，带时区，如 `2026-11-27T16:00:00+08:00`
- 口令类字段：文件中只存哈希，不存明文
- ID：字符串（建议 `ulid` / `uuid4`）
- 编码：UTF-8
- 文件根对象含 `version`（number）便于日后迁移

---

## 1. 逻辑表一览

| 逻辑表 | 文件 | 说明 |
|--------|------|------|
| users | `users.json` | 用户账号（含角色、允许 IP） |
| streams | `streams.json` | 视频流 |

密钥类配置不进上述业务 JSON，由后端环境变量持有 → **backend.md §1**、**§3.7**。

---

## 2. users（用户）

**文件**：`users.json`

无独立角色表 / `admin_ips`；`role` 为用户字段枚举，允许登录的 IP 用 `allowedIps` 挂在用户上。

```json
{
  "version": 1,
  "users": [
    {
      "id": "usr_01JBXXXXXXXXXXXXXXXXXXXX",
      "username": "admin",
      "passwordHash": "$2b$12$..............................................",
      "role": "admin",
      "allowedIps": [
        "203.0.113.10",
        "198.51.100.0/24"
      ],
      "displayName": "管理员",
      "enabled": true,
      "createdAt": "2026-11-27T12:00:00+08:00",
      "updatedAt": "2026-11-27T12:00:00+08:00"
    },
    {
      "id": "usr_01JBYYYYYYYYYYYYYYYYYYYY",
      "username": "alice",
      "passwordHash": "$2b$12$..............................................",
      "role": "user",
      "allowedIps": [],
      "displayName": "Alice",
      "enabled": true,
      "createdAt": "2026-11-27T13:00:00+08:00",
      "updatedAt": "2026-11-27T13:00:00+08:00"
    }
  ]
}
```

### 字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 主键 |
| `username` | string | 是 | 登录名，全局唯一 |
| `passwordHash` | string | 是 | 登录密码哈希 |
| `role` | string | 是 | `admin` \| `user` |
| `allowedIps` | string[] | 是 | 该用户允许的 IP 或 CIDR；普通用户一般为 `[]` |
| `displayName` | string | 否 | 展示名 |
| `enabled` | bool | 是 | 是否启用 |
| `createdAt` | string | 是 | 创建时间 |
| `updatedAt` | string | 是 | 最后修改时间 |

### 数据约束

- `username` 唯一。
- `role` 仅允许 `admin` \| `user`。
- `passwordHash` 必须有值。
- `allowedIps` 必须存在（可为 `[]`）；元素为 IPv4/IPv6 或 CIDR 字符串。

业务规则（谁可创建、JWT、IP 登录如何启用、搜索）→ **backend.md** / **structure.md**。

---

## 3. streams（视频流）

**文件**：`streams.json`

```json
{
  "version": 1,
  "streams": [
    {
      "id": "str_01JBZZZZZZZZZZZZZZZZZZZZ",
      "name": "周五电影",
      "creatorUserId": "usr_01JBXXXXXXXXXXXXXXXXXXXX",
      "creatorName": "管理员",
      "playPasswordHash": "$2b$12$..............................................",
      "ingestUrl": "rtmp://your-domain.com/live",
      "streamKey": "movie_room_1",
      "playPathPrefix": "/live/movie",
      "enabled": true,
      "createdAt": "2026-11-27T14:00:00+08:00",
      "updatedAt": "2026-11-27T15:00:00+08:00"
    }
  ]
}
```

### 字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 主键 |
| `name` | string | 是 | 视频流名称 |
| `creatorUserId` | string | 是 | 创建者，对应 `users.id` |
| `creatorName` | string | 是 | 创建者展示名冗余，避免列表联查 |
| `playPasswordHash` | string | 是 | 流播放密码哈希；记录上必须始终有值 |
| `ingestUrl` | string \| null | 否 | 推流服务器地址 |
| `streamKey` | string \| null | 否 | 推流串流密钥 / 流名 |
| `playPathPrefix` | string \| null | 否 | HLS 目录前缀，如 `/live/movie`；入口文件为 `{prefix}/index.m3u8` |
| `enabled` | bool | 是 | 是否启用 |
| `createdAt` | string | 是 | 创建时间 |
| `updatedAt` | string | 是 | 最后修改时间 |

### 数据约束

- `playPasswordHash` 不允许空或缺失。
- `creatorUserId` 应指向已存在用户（软约束，由后端写入时保证）。

创建时默认填什么、接口返回哪些字段 → **backend.md**（创建默认值、字段可见性）。

---

## 4. 关系示意

```
users 1 ──< streams.creatorUserId
```

无多对多、无角色表、无评论/弹幕表。
