@echo off
REM Build vaultd + vaultctl (host gnu tanpa MSVC/admin, linker winlibs GCC).
REM Hasil: D:\tools\target\release\vaultd.exe dan vaultctl.exe

set RUSTUP_HOME=D:\tools\rustup
set CARGO_HOME=D:\tools\cargo
set PATH=D:\tools\winlibs\mingw64\bin;%PATH%

cd /d "%~dp0"
"%CARGO_HOME%\bin\cargo.exe" build --release
if errorlevel 1 (
  echo BUILD GAGAL
  pause
  exit /b 1
)
echo.
echo Build selesai: D:\tools\target\release\vaultd.exe
pause