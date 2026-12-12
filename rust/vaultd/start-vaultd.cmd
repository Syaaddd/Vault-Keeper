@echo off
REM Jalankan layanan monitoring vault (vaultd) di latar, lalu buka browser.
REM Build ulang: lihat build.cmd. Port dan path vault bisa diubah di bawah.

set RUSTUP_HOME=D:\tools\rustup
set CARGO_HOME=D:\tools\cargo
set PATH=D:\tools\winlibs\mingw64\bin;%PATH%

set VAULT_PATH=D:\obsidian\AsistenObsidian
if not defined VAULTD_PORT set VAULTD_PORT=8787

if not exist "D:\tools\target\release\vaultd.exe" (
  echo vaultd.exe belum ada. Jalankan build.cmd dulu.
  pause
  exit /b 1
)

start "vaultd" /min "D:\tools\target\release\vaultd.exe"
timeout /t 3 >nul
start "" "http://127.0.0.1:%VAULTD_PORT%/api/metrics"