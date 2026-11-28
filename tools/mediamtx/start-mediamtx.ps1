# Start local MediaMTX for OBS / backend testing.
# Requires ports 1935 (RTMP), 8888 (HLS), 9997 (API).
# If Cursor Remote SSH is forwarding these ports, stop the forward first.

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

$exe = Join-Path $here "mediamtx.exe"
$yml = Join-Path $here "mediamtx.yml"
if (-not (Test-Path $exe)) { throw "missing mediamtx.exe in $here" }
if (-not (Test-Path $yml)) { throw "missing mediamtx.yml in $here" }

foreach ($p in 1935, 8888, 9997) {
  $busy = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
  if ($busy) {
    Write-Warning "port $p already in use (PID $($busy[0].OwningProcess)). Local MediaMTX may fail to bind."
  }
}

Write-Host "OBS:  Server=rtmp://127.0.0.1/live   Key=movie"
Write-Host "HLS:  http://127.0.0.1:8888/live/movie/index.m3u8"
Write-Host "API:  http://127.0.0.1:9997/v3/paths/list"
Write-Host "Starting MediaMTX..."
& $exe $yml
