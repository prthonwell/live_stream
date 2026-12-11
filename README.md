# live_stream

单机直播观看站：Vue 前端 + FastAPI 后端 + Nginx + 流媒体（MediaMTX/SRS）。设计说明见 `docs/`。

## 本地开发

### 后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

种子账号（`data/users.json`）：

- 管理员：`admin` / `admin123`
- 普通用户：`alice` / `123456`

### 前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 Vite 地址（默认 `http://127.0.0.1:5173`），API 经代理转到 `:8000`。

### 播放与推流

1. 可推流账号打开「我的推流」→ 新建推流（`publishIp` / `streamKey` / `ingestUrl` / 分辨率等）；`publishKey` 自动生成，用「复制 OBS 密钥」。
2. OBS：服务器填 `ingestUrl`（如 `rtmp://127.0.0.1:1935/live`），串流密钥填 `streamKey?pass=publishKey`。
3. 广场「创建房间」→ 配置里绑定一条推流；播放路径自动为 `/live/{streamKey}`。
4. 流媒体输出 HLS 后，观众进播放页 → 输入播放密码（新建默认 `123456`）。

数据表：`users`（含 `canPublish`）、`publish_streams`（推流）、`live_rooms`（房间，经 `publishStreamId` 绑定推流）。变更说明见后续 `docs/upgrade1.1.md`。

Nginx 示例：`deploy/nginx.conf.example`。签名校验可对接 `GET /api/internal/verify-play`。

## 目录

```
backend/     FastAPI
frontend/    Vue 3 + Vite
data/        JSON（users / live_rooms / publish_streams；勿提交生产密钥）
deploy/      Nginx 示例
docs/        设计文档
```
