# 前端实现说明（Vue 3）

功能总览见 [structure.md](./structure.md)，接口与加密细则见 [backend.md](./backend.md)，数据见 [data.md](./data.md)。

## 1. 实现概要

| 项 | 约定 |
|----|------|
| 框架 | Vue 3 + Vue Router +（建议）Pinia |
| 构建 | Vite |
| HTTP | axios / fetch 封装；基址 `/api` |
| 播放器 | Video.js（含 HLS）或 hls.js + `<video>` |
| Token | `sessionStorage` 存 `accessToken`；过期 **4h** 回登录页 |
| 部署 | `npm run build` → `dist` 交 Nginx |
| 视觉 | 借鉴 YouTube：**红 + 白**简洁风；**布局简单**，支持平板与手机（见 §1.1～§1.2） |

建议目录：

```
frontend/
  src/
    api/           # auth / users / streams
    stores/        # user、可选 playSession
    router/
    views/
      LoginView.vue
      StreamPlazaView.vue
      UserManageView.vue
      StreamPlayView.vue
    components/
      StreamCard.vue
      StreamConfigDialog.vue
      UserFormDialog.vue
      Player.vue
    utils/http.ts
  index.html
```

路由：

| path | name | meta |
|------|------|------|
| `/login` | login | `guest` |
| `/streams` | streams | `requiresAuth` |
| `/streams/:id/play` | stream-play | `requiresAuth` |
| `/users` | users | `requiresAuth` + `requiresAdmin` |
| `/` | | 重定向 `/streams` |

守卫：无 token → `/login`；非 admin 进 `/users` → `/streams`；已登录进 `/login` → `/streams`。  
导航栏：`role === 'user'` **不渲染**「用户管理」入口。

### 1.1 UI 风格（YouTube 式红白）

借鉴 YouTube 的**红白简洁**观感，不抄商标/Logo，只统一配色与布局气质。

| 角色 | 建议 |
|------|------|
| 主色（红） | 约 `#FF0000` / `#E53935`：主按钮、当前导航、关键操作、播放态小点 |
| 背景 | 白 `#FFFFFF`；弱分区用浅灰 `#F9F9F9` / `#F2F2F2` |
| 文字 | 主文近黑 `#0F0F0F`；次要 `#606060` |
| 边框/分割 | 细线 `#E5E5E5`，少阴影、少圆角堆叠 |
| 顶栏 | 白底 + 底部分割线；左侧产品名；中部搜索（广场）；右侧用户区 |
| 广场 | 卡片式流列表：上方 16:9 占位/封面区，下方标题 + 创建者；admin 配置按钮次要样式 |
| 播放页 | 黑底播放器区域 + 白底信息/密码区，接近「上播放、下信息」 |
| 登录 / 用户管理 | 白底表单，主按钮红色；表格干净、行悬停浅灰 |

CSS 变量示例（实现时放入全局样式）：

```css
:root {
  --yt-red: #ff0000;
  --yt-bg: #ffffff;
  --yt-bg-muted: #f9f9f9;
  --yt-text: #0f0f0f;
  --yt-text-secondary: #606060;
  --yt-border: #e5e5e5;
}
```

避免：大面积紫色渐变、厚重多层阴影、过量圆角胶囊按钮；保持「白底 + 红强调 + 信息清晰」。

### 1.2 布局与响应式（平板 / 手机）

原则：**布局简单**，优先单列、少嵌套；桌面、平板、手机都能完整完成登录、逛广场、播放、（管理员）用户管理与流配置。

| 断点（建议） | 宽度 | 布局要点 |
|--------------|------|----------|
| 手机 | `< 768px` | 顶栏精简（搜索可折叠或置顶全宽）；广场 **单列**卡片；播放器全宽；表单全宽、主按钮易点 |
| 平板 | `768px～1024px` | 广场约 **2 列**；播放区仍偏上、信息在下或窄侧栏 |
| 桌面 | `> 1024px` | 广场 **3～4 列**；顶栏：Logo + 搜索 + 用户区一排 |

其它约定：

- `viewport` meta 正确；避免横向滚动。  
- 可点区域足够大（约 ≥ 44px）；弹窗在小屏近全宽或底部抽屉式均可，保持简单。  
- 播放页小屏：**先播放器、后密码/标题**；全屏用播放器自带能力。  
- 用户管理表格小屏可改为卡片列表或横向滑动，不要挤碎列。  
- 不依赖 hover 才能完成的关键操作（手机无悬停）。

---

## 2. 前端与加密相关约定

前端**不实现** bcrypt / HMAC 签发；只正确携带与保管后端下发的凭证。

| 凭证 | 存哪 | 用法 |
|------|------|------|
| `accessToken` | sessionStorage | 所有需登录请求 Header：`Authorization: Bearer …` |
| `playSessionToken` | 内存或 sessionStorage（按 streamId） | 仅刷新播放 URL；勿写入可分享 query |
| `playUrl` | 组件状态 | 交给播放器；勿放进浏览器地址栏长期参数 |

注意：

- 登录密码、流播放密码仅在 HTTPS 下 POST body 提交，前端不做额外加密。
- 不要把 `streamKey`、永久无签名 m3u8 写进源码或 localStorage 长期缓存。
- 生产与 API **同域**，避免 token 跨域泄露；开发用 Vite proxy。

---

## 3. HTTP 封装

- 请求拦截器：附加 Bearer token。  
- 响应：业务 `code !== 0` 或 HTTP 401 → 清 token 并跳转登录（播放密码错误 40301 除外，仅提示）。  
- 统一解析：

```ts
interface ApiResult<T> {
  code: number
  message: string
  data: T
}
```

---

## 4. 页面实现与所用接口

### 4.1 登录页 `LoginView`

**行为**

1. 表单：用户名、密码。  
2. 调用登录接口；成功写入 token + user 到 store。  
3. 跳转 `/streams`。

**接口**：`POST /api/auth/login`

**请求参数**

| 字段 | 类型 | 必填 |
|------|------|------|
| username | string | 是 |
| password | string | 是 |

**返回 `data`**

| 字段 | 类型 | 前端用法 |
|------|------|----------|
| accessToken | string | 持久化到 sessionStorage |
| tokenType | string | 固定 Bearer，可忽略 |
| expiresIn | number | 14400；可用于本地过期提示 |
| user.id | string | store |
| user.username | string | 展示 |
| user.displayName | string \| null | 展示 |
| user.role | `"admin"` \| `"user"` | 控制导航与按钮 |

错误：展示 `message`（用户名或密码错误）。

可选挂载后调 `GET /api/auth/me` 校验已有 token。

---

### 4.2 视频流广场 `StreamPlazaView`

**行为**

1. 进入拉列表；搜索框防抖（约 300ms）带 `q` 重拉。  
2. 点击卡片 → `/streams/:id/play`。  
3. **admin**：显示「创建视频流」；每张卡片显示「配置」。  
4. 创建：`POST /api/streams` 后刷新列表或打开配置框。  
5. 配置：先 `GET /api/streams/{id}` 填表，提交 `PUT /api/streams/{id}`。

#### `GET /api/streams`

**Query**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| q | string | 否 | 搜名称 + 创建者 |

**返回 `data`**：`StreamListItem[]`

| 字段 | 类型 | 展示 |
|------|------|------|
| id | string | 路由 |
| name | string | 标题 |
| creatorName | string | 创建者 |
| enabled | bool | 禁用态样式（admin） |
| createdAt / updatedAt | string | 可选 |

admin 若列表已含 `ingestUrl` 等可少打详情；否则配置时再 GET。

#### `POST /api/streams`（admin）

**请求**

| 字段 | 类型 | 必填 |
|------|------|------|
| name | string | 否 |

**返回 `data`**：新建流管理对象（见下 `StreamAdmin`），前端可立即打开配置弹窗。

#### `GET /api/streams/{id}`（admin）

**路径参数**：`id`

**返回 `data`**：`StreamAdmin`

| 字段 | 类型 |
|------|------|
| id | string |
| name | string |
| creatorUserId | string |
| creatorName | string |
| ingestUrl | string \| null |
| streamKey | string \| null |
| playPathPrefix | string \| null | 如 `/live/movie`；播放入口 `{prefix}/index.m3u8` |
| enabled | bool |
| createdAt | string |
| updatedAt | string |

配置表单：名称、ingestUrl、streamKey、playPathPrefix、播放密码（**留空=不修改**；不可清除）、enabled。  
创建后默认播放密码由后端写入（明文默认 `123456`，见 **backend.md §1.1**）；表单可提示管理员修改，前端不负责生成默认哈希。

#### `PUT /api/streams/{id}`（admin）

**请求**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 否 | |
| ingestUrl | string \| null | 否 | |
| streamKey | string \| null | 否 | |
| playPathPrefix | string \| null | 否 | 目录前缀，播放为 `{prefix}/index.m3u8` |
| playPassword | string | 否 | 不改则不传；若传必须非空（禁止清空） |
| enabled | bool | 否 | |

**返回 `data`**：更新后的 `StreamAdmin`。成功后关弹窗并刷新广场。

---

### 4.3 播放页 `StreamPlayView`

**行为**

1. 未持有该流有效 `playSessionToken` 时：显示密码框。  
2. 提交 `POST /api/streams/{id}/play`。  
3. 成功：保存 `playSessionToken`，把 `playUrl` 交给 `Player`。  
4. **自动续签**：按 `refreshAfter`（约 8 分钟）定时调用 refresh；仅当本地 **accessToken 未过期** 且持有有效 `playSessionToken` 时续签。任一方过期 → 停定时器；access 过期跳转登录，仅 playSession 过期则回到密码框。  
5. 播放器：全屏、音量；单码率则画质控件可隐藏或固定一档。  
6. `status !== 'live'` 或 `playUrl == null`：提示未开播/未配置。

#### `POST /api/streams/{id}/play`

**请求**

| 字段 | 类型 | 必填 |
|------|------|------|
| playPassword | string | 是 |

**返回 `data`**：`PlayInfo`

| 字段 | 类型 | 前端用法 |
|------|------|----------|
| streamId | string | 校验路由 id |
| name | string | 页标题 |
| protocol | string | 期望 `hls` |
| playUrl | string \| null | 播放器 source（**单次约 10 分钟**） |
| expiresAt | string \| null | 可选展示 |
| expiresIn | number | 期望 **600** |
| refreshAfter | number | 期望 **480**；到点自动 refresh 续期 |
| status | string | UI 状态 |
| playSessionToken | string | 存起来供续签（约 4h） |

错误 `40301`：密码错误，留在密码框。

#### `POST /api/streams/{id}/play/refresh`

**请求**

| 字段 | 类型 | 必填 |
|------|------|------|
| playSessionToken | string | 是 |

**返回 `data`**：同 `PlayInfo`；更新播放器 URL（可无缝切换），更新 token。

组件卸载时清续签定时器；可选清 `playSessionToken`。  
refresh 若 401：清登录态回 `/login`；若 playSession 无效：清会话回密码输入。

---

### 4.4 用户管理 `UserManageView`（admin）

**行为**

1. 搜索防抖 → `GET /api/users?q=`。  
2. 创建 / 编辑弹窗 → `POST` / `PUT`。  
3. 列表不展示哈希；密码仅表单提交。

#### `GET /api/users`

**Query**：`q` 可选。

**返回 `data`**：`UserPublic[]`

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

#### `POST /api/users`

**请求**

| 字段 | 类型 | 必填 |
|------|------|------|
| username | string | 是 |
| password | string | 是 |
| displayName | string | 否 |
| role | string | 否，默认 user |
| allowedIps | string[] | 否，默认 `[]`（管理员可配 IP） |
| enabled | bool | 否，默认 true |

**返回 `data`**：`UserPublic`。

#### `PUT /api/users/{id}`

**请求**（字段均可选）

| 字段 | 类型 | 说明 |
|------|------|------|
| password | string | 不改则不传 |
| displayName | string | |
| role | string | |
| allowedIps | string[] | |
| enabled | bool | |

**返回 `data`**：`UserPublic`。

#### `DELETE /api/users/{id}`（若后端实现）

成功后从列表移除或改为禁用展示。

---

## 5. 播放器组件 `Player`

**入参**：`playUrl: string`、可选 `title`。

**能力**：播放/暂停、音量、静音、全屏；HLS 用 Video.js 或 hls.js。  
`playUrl` 变化时重新 load；签名过期前由父组件 refresh 换新 URL。

---

## 6. 调用时序（登录 → 播放）

```
LoginView          POST /auth/login
     ↓
Plaza              GET /streams?q=
     ↓ 点击
PlayView           输入流密码
                   POST /streams/:id/play
     ↓
Player(playUrl)    定时 POST /streams/:id/play/refresh
```

管理员配置旁路：`POST /streams` → `PUT /streams/:id`（名称/链接/播放密码）。
