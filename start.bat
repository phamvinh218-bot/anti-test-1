@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
set "APP_DIR=%CD%"

where python >nul 2>&1
if errorlevel 1 (
    echo [LỖI] Không tìm thấy Python trong biến môi trường PATH.
    echo Vui lòng cài đặt Python 3.12+ và bật tùy chọn "Add Python to PATH" trước khi chạy lại.
    pause
    popd
    exit /b 1
)

if defined PODO_PORT (
    set "PORT=%PODO_PORT%"
) else (
    set "PORT=8765"
)

set "HEALTH_URL=http://127.0.0.1:%PORT%/api/health"
set "APP_URL=http://127.0.0.1:%PORT%"

python -c "import urllib.request, json, sys; r=urllib.request.urlopen(sys.argv[1], timeout=1.5); d=json.loads(r.read().decode('utf-8')); sys.exit(0 if r.status==200 and d.get('service')=='podo-full' else 1)" "%HEALTH_URL%" >nul 2>&1
if not errorlevel 1 (
    echo Máy chủ PODO-full đã chạy sẵn tại %APP_URL%.
    echo Đang mở trình duyệt...
    start "" "%APP_URL%"
    popd
    exit /b 0
)

echo Đang khởi chạy máy chủ PODO-full trên cổng %PORT%...
start "PODO-full Server" /D "%APP_DIR%" cmd /k "python app.py --port %PORT%"

python -c "import urllib.request,json,time,sys; u=sys.argv[1]; end=time.time()+10.0; code=chr(10).join(['ok=False','while time.time()<end:',' try:','  r=urllib.request.urlopen(u,timeout=1.0)','  d=json.loads(r.read().decode())','  if r.status==200 and d.get(sys.argv[2])==sys.argv[3]: ok=True; break',' except Exception: pass',' time.sleep(0.25)','sys.exit(0 if ok else 1)']); exec(code)" "%HEALTH_URL%" "service" "podo-full"

if errorlevel 1 (
    echo [CẢNH BÁO] Máy chủ chưa phản hồi sau 10 giây.
    echo Vui lòng kiểm tra cửa sổ "PODO-full Server" để xem thông báo chi tiết.
    pause
    popd
    exit /b 1
)

echo Máy chủ đã sẵn sàng! Đang mở trình duyệt tới %APP_URL% ...
start "" "%APP_URL%"
echo.
echo Hướng dẫn nhanh:
echo   - Cửa sổ "PODO-full Server" đang chạy nền để lưu dữ liệu SQLite.
echo   - Để dừng ứng dụng, hãy chuyển sang cửa sổ đó và nhấn Ctrl+C hoặc đóng cửa sổ.
popd
exit /b 0
