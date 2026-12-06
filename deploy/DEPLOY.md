# 服务器部署（Ubuntu）

默认安装目录：`/opt/live_stream`  
后端使用**服务器本机 Python3**（系统环境），不创建 `.venv`。

## 1. 上传并解压

本机：

```powershell
scp e:\py\live_stream\release\live_stream_deploy.zip root@47.112.142.86:/opt/
```

服务器：

```bash
cd /opt
apt install -y unzip python3 python3-pip python3-venv
unzip -o live_stream_deploy.zip -d live_stream
cd /opt/live_stream
```

> 若 `pip install` 提示需要虚拟环境（Ubuntu 24.04 常见），可二选一：  
> - `pip3 install -r requirements.txt --break-system-packages`（本机专用小机器可接受）  
> - 或 `apt install -y python3-fastapi` 等（版本可能偏旧，优先用 pip）

## 2. 后端（系统 Python）

```bash
cd /opt/live_stream/backend
pip3 install -r requirements.txt --break-system-packages
cp /opt/live_stream/deploy/env.production.example .env
nano .env   # 务必改 JWT_SECRET / PLAY_URL_SECRET
```

手动试跑：

```bash
cd /opt/live_stream/backend
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

systemd 常驻：

```bash
cp /opt/live_stream/deploy/live-stream-api.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now live-stream-api
curl -sS http://127.0.0.1:8000/api/health
```

服务启动命令为：`/usr/bin/python3 -m uvicorn ...`（不依赖 `.venv`）。

若你已经用旧版带 `.venv` 的 unit 跑着，覆盖 service 后执行：

```bash
systemctl daemon-reload
systemctl restart live-stream-api
```

## 3. 前端静态文件

```bash
mkdir -p /var/www/live_stream/frontend
rm -rf /var/www/live_stream/frontend/dist
cp -a /opt/live_stream/frontend/dist /var/www/live_stream/frontend/
```

## 4. Nginx

```bash
apt install -y nginx
cp /opt/live_stream/deploy/nginx.conf.example /etc/nginx/sites-available/live_stream
ln -sf /etc/nginx/sites-available/live_stream /etc/nginx/sites-enabled/live_stream
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
```

确认 `root` 指向 `/var/www/live_stream/frontend/dist`。

浏览器打开：`http://47.112.142.86/`

## 5. 防火墙

轻量防火墙放行：`22`、`80`、`1935`（推流）。HTTPS 再开 `443`。

## 6. 流媒体（MediaMTX）

将 `deploy/mediamtx.yml` 拷到 `/opt/mediamtx/mediamtx.yml`，并用 `deploy/mediamtx.service` 常驻。  
确认 `authHTTPAddress` 指向本机 FastAPI（默认 `http://127.0.0.1:8000/api/internal/mediamtx-auth`）。  
OBS：服务器 `rtmp://<公网>/live`；串流密钥写成 `movie?pass=<推流密钥>`（密钥在网站「编辑资料」里生成，32 位；IP 须在账号推流 IP 白名单内）。  
网站配置时从 MediaMTX 已接入流中选择；`playPathPrefix` 形如 `/live/movie`（播放入口 `/live/movie/index.m3u8`）。

本地也可用解压目录下的 `python serve_local.py`（静态 + 反代 `/api` 与 `/live`，监听 `127.0.0.1:8080`）。
