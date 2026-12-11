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
| users | `users.json` | 用户账号（含角色、允许 IP、推流权限等） |
| live_rooms | `live_rooms.json` | **直播房间**（业务房间；不是 MediaMTX 实时路径表） |

密钥类配置不进上述业务 JSON，由后端环境变量持有 → **backend.md §1**、**§3.7**。

> 历史文件名 `streams.json` 已废弃；启动时若仍存在会迁移为 `live_rooms.json`。

---

## 2. users（用户）

**文件**：`users.json`

无独立角色表；`role` 为用户字段枚举。推流相关字段见 **upgrade1.0.md**（`canPublish` / `publishIps` / `publishKey` / `avatar` 等以代码为准）。

```json
{
  "version": 1,
  "users": [
    {
      "id": "usr_01JBXXXXXXXXXXXXXXXXXXXX",
      "username": "admin",
      "passwordHash": "$2b$12$..............................................",
      "role": "admin",
      "allowedIps": [],
      "displayName": "管理员",
      "enabled": true,
      "createdAt": "2026-11-27T12:00:00+08:00",
      "updatedAt": "2026-11-27T12:00:00+08:00"
    }
  ]
}
```

### 字段（核心）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 主键 |
| `username` | string | 是 | 登录名，全局唯一 |
| `passwordHash` | string | 是 | 登录密码哈希 |
| `role` | string | 是 | `admin` \| `user` |
| `allowedIps` | string[] | 是 | 预留；可为 `[]` |
| `displayName` | string | 否 | 展示名 |
| `enabled` | bool | 是 | 是否启用 |
| `createdAt` | string | 是 | 创建时间 |
| `updatedAt` | string | 是 | 最后修改时间 |

---

## 3. live_rooms（直播房间）

**文件**：`live_rooms.json`

业务上的「房间」配置表：名称、房主、播放密码、推流绑定（`ingestUrl` / `streamKey` / `playPathPrefix`）。  
真正在推的路径 / RTMP 连接由 **MediaMTX** 运行时提供，不在本表。

```json
{
  "version": 1,
  "live_rooms": [
    {
      "id": "str_01JBZZZZZZZZZZZZZZZZZZZZ",
      "name": "周五电影",
      "creatorUserId": "usr_01JBXXXXXXXXXXXXXXXXXXXX",
      "creatorName": "管理员",
      "playPasswordHash": "$2b$12$..............................................",
      "ingestUrl": "rtmp://your-domain.com/live",
      "streamKey": "movie",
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
| `id` | string | 是 | 房间主键 |
| `name` | string | 是 | 房间名称 |
| `creatorUserId` | string | 是 | 房主，对应 `users.id` |
| `creatorName` | string | 是 | 房主展示名冗余 |
| `playPasswordHash` | string | 是 | 进房播放密码哈希 |
| `ingestUrl` | string \| null | 否 | 推流服务器地址 |
| `streamKey` | string \| null | 否 | 推流路径名（OBS 串流名，非 publishKey） |
| `playPathPrefix` | string \| null | 否 | HLS 目录前缀，如 `/live/movie`；入口 `{prefix}/index.m3u8` |
| `enabled` | bool | 是 | 是否启用 |
| `createdAt` | string | 是 | 创建时间 |
| `updatedAt` | string | 是 | 最后修改时间 |

### 数据约束

- `playPasswordHash` 不允许空或缺失。
- `creatorUserId` 应指向已存在用户；可推流用户通常每人最多一个房间（业务约束）。

HTTP 接口路径目前仍为 `/api/streams/*`（历史命名）；存储层已统一为 `live_rooms`。

---

## 4. 关系示意

```
users 1 ──< live_rooms.creatorUserId
```

无多对多、无角色表。在线观看 / 聊天为内存结构，不落本表。
