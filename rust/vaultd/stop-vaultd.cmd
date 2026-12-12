@echo off
REM Hentikan layanan vaultd.
taskkill /F /IM vaultd.exe >nul 2>&1
if errorlevel 1 (echo vaultd tidak jalan) else (echo vaultd dihentikan)
exit /b 0
