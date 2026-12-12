@echo off
rem Pasang autostart vaultd lewat Task Scheduler (pemicu ONLOGON). Hak admin diperlukan,
rem jadi skrip ini meminta elevasi sendiri lewat UAC. Hapus task: lihat baris terakhir.
set "TASK=vaultd autostart"
set "TARGET=D:\tools\work\Vault-Keeper\rust\vaultd\start-vaultd.cmd"
net session >nul 2>&1
if errorlevel 1 (
  echo Meminta hak admin lewat UAC...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
schtasks /Create /F /TN "%TASK%" /SC ONLOGON /RL LIMITED /TR "%TARGET%"
if errorlevel 1 (
  echo GAGAL memasang task. Salin pesan di atas saat melapor.
) else (
  echo OK: task "%TASK%" terpasang. vaultd akan jalan sendiri tiap logon.
  echo Cek   : schtasks /Query /TN "%TASK%" /V /FO LIST
  echo Uji   : schtasks /Run /TN "%TASK%"
  echo Hapus : schtasks /Delete /TN "%TASK%" /F
)
echo.
pause
