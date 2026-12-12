@echo off
REM Jalankan layanan monitoring vault (vaultd) di latar, lalu buka browser.
REM Build ulang: build.cmd. Hentikan: stop-vaultd.cmd.
REM Path ditulis dengan garis miring depan supaya tidak ada urutan escape di berkas batch.

set RUSTUP_HOME=D:/tools/rustup
set CARGO_HOME=D:/tools/cargo
set PATH=D:/tools/winlibs/mingw64/bin;%PATH%

set VAULT_PATH=D:/obsidian/AsistenObsidian
if not defined VAULTD_PORT set VAULTD_PORT=8787
set LOG=%LOCALAPPDATA%/vaultd/vaultd.log
if not exist "%LOCALAPPDATA%/vaultd" mkdir "%LOCALAPPDATA%/vaultd"

if not exist "D:/tools/target/release/vaultd.exe" (
  echo vaultd.exe belum ada. Jalankan build.cmd dulu.
  pause
  exit /b 1
)

REM Hentikan instance lama dulu supaya port tidak bentrok.
taskkill /F /IM vaultd.exe >nul 2>&1
start "vaultd" /min cmd /c ""D:/tools/target/release/vaultd.exe" >>"%LOG%" 2>&1"

set /a n=0
:wait
curl -s -o nul "http://127.0.0.1:%VAULTD_PORT%/api/health"
if not errorlevel 1 goto up
ping -n 2 127.0.0.1 >nul
set /a n+=1
if %n% lss 20 goto wait
echo vaultd TIDAK naik dalam 20 detik. Isi log:
type "%LOG%"
pause
exit /b 1

:up
echo vaultd hidup di http://127.0.0.1:%VAULTD_PORT%  (log: %LOG%)
start "" "http://127.0.0.1:%VAULTD_PORT%/api/metrics"
