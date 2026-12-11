# upgrade 1.1

相对 **1.0**（见 `upgrade1.0.md`）的增量说明。1.0 文档保持不改；本文件描述 1.1 已落地与待落地能力。

---

## 0. 目标摘要

| 方向 | 说明 |
|------|------|
| 推流表独立 | 新增 `publish_streams`；OBS 配置与鉴权以本表为准 |
| 去重字段 | `users` / `live_rooms` 不再存推流 IP、密钥、ingest/streamKey/playPathPrefix |
| 房间绑定推流 | `live_rooms.publishStreamId` → 播放路径推导为 `/live/{mtxPath}` |
| 推流状态机 | `enabled` → `status`；抽检码率/分辨率；不合规踢流 |
| 校验队列 | auth 入队；双 worker 异步探测（MTX API，不用 ffmpeg） |

页面入口：**我的推流**（`/publish`）；旧「路径 + 连接」双栏管理页收敛到推流表。

---

## 1. 数据模型

### 1.1 逻辑表

| 表 | 文件 | 职责 |
|----|------|------|
| users | `users.json` | 账号；仅保留 `canPublish` 权限位 |
| live_rooms | `live_rooms.json` | 观看房间；绑定一条推流 |
| publish_streams | `publish_streams.json` | OBS 推流配置与运行状态 |

关系：

```
users 1 ──< live_rooms.creatorUserId
users 1 ──< publish_streams.ownerUserId
live_rooms.publishStreamId ──> publish_streams.id
```

### 1.2 users（相对 1.0 删除）

删除（迁到 `publish_streams`）：

- `publishIps`
- `publishKey`

保留：`canPublish`（admin 恒为 true）、`avatar` 等。

资料页 / 用户管理不再编辑推流 IP、生成用户级密钥。

### 1.3 live_rooms（相对 1.0 变更）

删除：`ingestUrl`、`streamKey`、`playPathPrefix`。

新增：

| 字段 | 说明 |
|------|------|
| `publishStreamId` | 绑定的推流 id；未绑定不可播 |

播放：由绑定推流的 `mtxPath`（当前与 streamKey 相同）推导 HLS 前缀 `/live/{mtxPath}`，再签发 `playUrl`。

房间配置 UI：下拉选择推流，不再手填 MTX 三字段；**仅可选 `status=activated` 的推流**（抽检能力落地后强制；落地前可先选 enabled/全部自己的）。

### 1.4 publish_streams（1.1 核心表）

```json
{
  "id": "pub_...",
  "name": "本机电影推流",
  "publishIp": "127.0.0.1",
  "streamKey": "movie",
  "mtxPath": "movie",
  "mtxConnId": null,
  "publishKey": "32位hex",
  "resolution": "1080p60",
  "bitrateKbps": 6000,
  "ingestUrl": "rtmp://127.0.0.1:1935/live",
  "ownerUserId": "usr_...",
  "ownerName": "管理员",
  "status": "init",
  "info": "",
  "createdAt": "...",
  "updatedAt": "..."
}
```

| 字段 | 说明 |
|------|------|
| `publishIp` | 允许推流的客户端 IP |
| `streamKey` | OBS 串流名（业务配置） |
| `mtxPath` | MediaMTX path；**当前与 `streamKey` 相同**；kick/查 path/HLS 一律用它 |
| `mtxConnId` | MTX RTMP 连接 UUID；auth 的 `id` 或 worker 补写；断线清空 |
| `publishKey` | 32 位鉴权密钥；OBS：`{streamKey}?pass={publishKey}` |
| `resolution` | `1080p60` \| `1440p30` |
| `bitrateKbps` | `4000` \| `6000` \| `8000`（创建/编辑时选） |
| `ingestUrl` | 如 `rtmp://host:1935/live` |
| `status` | 见 §2 |
| `info` | 人类可读说明（原因 + 操作人/系统） |

权限：

- 所有登录用户可见「我的推流」页
- 管理员：CRUD 全部
- `canPublish`：CRUD 自己的
- 无推流权限：只读空列表

---

## 2. 推流 status 状态机

| status | 含义 |
|--------|------|
| `init` | 刚创建 / 推流断开后回到可再推 |
| `testing` | 鉴权通过，抽检中 |
| `activated` | 分辨率+码率合格；**房间可绑定** |
| `rejected` | 抽检失败或未连上超次；**允许再次推流** |
| `disabled` | 人工停用；**唯一不可靠推流自动恢复** |

转换（约定）：

```
创建 → init
auth 通过（非 disabled）→ testing（写 mtxPath/mtxConnId，入队）
testing → 合格 activated
         → 不合格 / 超次 rejected（kick + info）
rejected 再推 → testing …
用户点停用 → disabled（info=操作人；有连接则 kick）
disabled → 需人工启用 → init
OBS 自断（轮询发现连接消失）→ init（清空 mtxConnId；info 可记「推流断开」）
         → 不得自动 disabled
```

`info` 示例：

- `管理员T 停用`
- `系统 分辨率不符 实际1920x1080 要求1440p30`
- `系统 码率不符 实测8200kbps 上限8000×110%=8800`
- `系统 5次未检测到推流连接`
- `alice 推流断开`（若做断开检测）

---

## 3. MediaMTX 鉴权（`POST /api/internal/mediamtx-auth`）

### 3.1 不变的职责

仍只做：`action=publish` + `publishKey` + `publishIp` + path/`streamKey`（及所属人可推流、未 disabled）。

通过 → **HTTP 200**；不通过 → **403**。

### 3.2 1.1 追加（通过时，仍须极快返回）

1. 更新该条：`status=testing`，`mtxPath`←`body.path`，`mtxConnId`←`body.id`（MTX 连接 UUID，RTMP 下可 kick）
2. 入校验队列：`{ publishStreamId, retryCount: 0, nextRetryAt: now+5s, mtxConnId }`
3. 立即 200（**禁止在 auth 内采样 5 秒**）

### 3.3 不通过时

- **key 未命中任何记录**：只 403，不改表
- **key 命中但 IP/path 不对**：403；可选写该条 `info`（勿轻易永久 `rejected`，避免误伤；再次推流仍允许进 testing）
- **`disabled`**：403，不入队

auth body 可用字段（MTX）：`ip`、`password`/`query`、`path`、`protocol`、**`id`**、`action`、`query` 等。

---

## 4. 校验队列与 worker

### 4.1 原则

- 使用 MediaMTX Control API：`width`/`height`（path tracks）、连接 `bytesReceived`
- **不用 ffmpeg**
- **2 个 worker**；同一 `publishStreamId` 同时只跑一单；写 JSON 文件需串行锁
- 进程重启：扫描 `status=testing` 重新入队

### 4.2 调度

- `now < nextRetryAt`：延迟等待（禁止忙等空转入队）
- 到点后探测

### 4.3 探测逻辑

1. 用 `mtxConnId` / `mtxPath` 确认仍在 publish；无连接 → `retryCount+1`，`nextRetryAt=now+5s` 再入队
2. `retryCount > 5`（仅「未连上/未 ready」）→ `rejected`，尝试 kick，`info` 说明未成功连接
3. path `ready` 后读分辨率；与表 `resolution` 规则比对
   - 不符 → **立即** `rejected` + kick + `info`（实际 vs 规划）——不占满 5 次
4. 分辨率 OK：对**同一** `mtxConnId` 间隔约 **5 秒** 采两次 `bytesReceived`
   - 估码率 kbps ≈ `(Δbytes × 8) / 5 / 1000`
   - 若 **> bitrateKbps × 110%** → `rejected` + kick + `info`（实测 vs 上限）
   - 否则 → `activated`，清理或更新 `info`

建议：`ready` 后再稍等 1～2 秒再开码率窗口，减少开播爬升误杀。  
帧率：API 不一定稳定提供；1.1 可先以宽高对齐 `1080p`/`1440p`，fps 作软约束或后续再加。

### 4.4 踢流

已有 `kick`（按 conn id / path）。rejected / disabled 时调用；失败只记 `info`，不阻塞状态写入。

### 4.5 OBS 自断检测（推荐）

定时轮询：`testing`/`activated` 且曾有 `mtxConnId` 的记录，连接已不存在 → 置 `init`、清空 `mtxConnId`（可选写 info）。  
**不要**因此变 `disabled`。  
（可选）MTX `runOnNotReady` 回调，非必须。

---

## 5. API / 前端（要点）

### 5.1 已有 / 保持

- `/api/publish-streams` CRUD、换密钥、分辨率枚举
- `/publish`「我的推流」；`/admin/media` → 重定向 `/publish`
- 房间 `PUT` 使用 `publishStreamId`

### 5.2 待补

| 项 | 说明 |
|----|------|
| 字段 | `status` 替代 `enabled`；`bitrateKbps`；`mtxPath`；`mtxConnId`；`info` |
| 列表/详情 | 展示 status、info、码率、mtx 连接摘要 |
| 创建/编辑 | 码率三选一；写 `mtxPath=streamKey` |
| 停用 | 操作 → `disabled` + 操作人写入 info + kick |
| 启用 | `disabled` → `init` |
| 房间下拉 | 仅 `activated`（管理员是否看全部 testing：产品自定，默认不可绑） |
| auth | 入队 + 写 mtx 字段（§3） |
| worker | 后台双协程/线程（§4） |

---

## 6. 与 1.0 文档关系

- **`docs/upgrade1.0.md`：不修改**（历史快照）。
- 字段真源以 **`docs/data.md`** + 本文件为准。
- README 已概述推流/房间绑定流程；细节以 1.1 为准。

---

## 7. 验收清单（建议）

- [ ] 新建推流为 `init`；无 `publishIps`/`publishKey` 在 users
- [ ] 房间无 ingest/streamKey/playPathPrefix；绑定 `publishStreamId` 可播
- [ ] OBS 正确密钥+IP → testing →（合格）activated；房间可选
- [ ] 分辨率错误 → rejected + 断流 + info
- [ ] 码率 > 设定×110% → rejected + 断流 + info
- [ ] 连不上超 5 次 → rejected
- [ ] rejected 可再推；disabled 不可推，需启用
- [ ] 用户停用 → disabled + info 含操作人
- [ ] OBS 自关 → init（非 disabled）
- [ ] auth 耗时短；双 worker 无忙等、同 id 不并行双检

---

## 8. 实现分期（建议）

| 阶段 | 内容 | 状态（文档撰写时） |
|------|------|-------------------|
| A | publish_streams 表 + 我的推流 CRUD + MTX 鉴权优先查表 | 已做 |
| B | users/live_rooms 去重 + publishStreamId 绑定播放 | 已做 |
| C | status/bitrate/mtxPath/mtxConnId/info + auth 入队 + 双 worker 抽检踢流 + 房间仅 activated | 后端已做（前端待跟） |
| D | 断开轮询、停用/启用 API；UI 打磨 | 后端已做（停用/启用 API + 断开轮询；前端待跟） |
