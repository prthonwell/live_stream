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
| users | `users.json` | 用户账号（含角色、推流权限等） |
| live_rooms | `live_rooms.json` | **直播房间**（观看房间配置） |
| publish_streams | `publish_streams.json` | **推流配置**（OBS 推流记录；「我的推流」页） |

密钥类配置不进上述业务 JSON，由后端环境变量持有 → **backend.md §1**、**§3.7**。

> 历史文件名 `streams.json` 已废弃；启动时若仍存在会迁移为 `live_rooms.json`。

---

## 2. users（用户）

**文件**：`users.json`

无独立角色表；`role` 为用户字段枚举。推流 IP / 密钥只存在 **publish_streams**，用户表仅保留 `canPublish` 权限位。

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
      "avatar": null,
      "canPublish": true,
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
| `avatar` | string \| null | 否 | 头像相对路径 |
| `canPublish` | bool | 是 | 是否允许推流 / 建房（admin 恒为 true） |
| `enabled` | bool | 是 | 是否启用 |
| `createdAt` | string | 是 | 创建时间 |
| `updatedAt` | string | 是 | 最后修改时间 |

---

## 3. live_rooms（直播房间）

**文件**：`live_rooms.json`

业务上的「房间」配置表：名称、房主、播放密码，以及绑定的推流（`publishStreamId`）。  
推流地址 / streamKey / 密钥只在 **publish_streams**；播放时由后端推导 HLS 前缀 `/live/{streamKey}`。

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
      "publishStreamId": "pub_...",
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
| `publishStreamId` | string \| null | 否 | 绑定的 `publish_streams.id`；未绑定则不可播 |
| `enabled` | bool | 是 | 是否启用 |
| `createdAt` | string | 是 | 创建时间 |
| `updatedAt` | string | 是 | 最后修改时间 |

### 数据约束

- `playPasswordHash` 不允许空或缺失。
- `creatorUserId` 应指向已存在用户；可推流用户通常每人最多一个房间（业务约束）。
- 不再在房间表存 `ingestUrl` / `streamKey` / `playPathPrefix`。

HTTP 接口路径目前仍为 `/api/streams/*`（历史命名）；存储层已统一为 `live_rooms`。

---

## 4. publish_streams（推流）

**文件**：`publish_streams.json`

每位可推流用户可维护自己的推流记录；管理员可管理全部。页面入口：**我的推流**（`/publish`）。

字段与状态机详见 **upgrade1.1.md**。摘要：

| 字段 | 说明 |
|------|------|
| `publishIp` | 允许推流的客户端 IP |
| `streamKey` | OBS 推流路径名（如 `movie`） |
| `mtxPath` | MediaMTX path（当前与 streamKey 相同） |
| `mtxConnId` | 当前 RTMP 连接 UUID；断线清空 |
| `publishKey` | 32 位鉴权密钥；OBS：`{streamKey}?pass={publishKey}` |
| `resolution` | `1080p60` \| `1440p30` |
| `bitrateKbps` | `4000` \| `6000` \| `8000` |
| `ingestUrl` | 推送地址，如 `rtmp://host:1935/live` |
| `ownerUserId` / `ownerName` | 所属人 |
| `status` | `init` \| `testing` \| `activated` \| `rejected` \| `disabled` |
| `info` | 状态说明（含操作人/系统原因） |

房间仅可绑定 `status=activated` 的推流。MediaMTX auth 通过后入抽检队列（双 worker）。

---

## 5. 关系示意

```
users 1 ──< live_rooms.creatorUserId
users 1 ──< publish_streams.ownerUserId
live_rooms.publishStreamId ──> publish_streams.id
```

无多对多、无角色表。在线观看 / 聊天为内存结构，不落盘。
