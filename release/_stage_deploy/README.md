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

1. 管理员登录 → 广场「创建视频流」→ 配置 `ingestUrl` / `streamKey` / `playPathPrefix`（如 `/live/movie`，播放入口为 `/live/movie/index.m3u8`）。
2. OBS 推流到 `ingestUrl`，串流密钥用 `streamKey`。
3. 流媒体输出 HLS 后，观众登录 → 进播放页 → 输入流密码（新建默认 `123456`）。

Nginx 示例：`deploy/nginx.conf.example`。签名校验可对接 `GET /api/internal/verify-play`。

## 目录

```
backend/     FastAPI
frontend/    Vue 3 + Vite
data/        JSON 数据（users.json / live_rooms.json；勿提交生产密钥）
deploy/      Nginx 示例
docs/        设计文档
```
