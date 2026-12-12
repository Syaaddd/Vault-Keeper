@echo off
rem Autostart vaultd saat logon. Dipasang tahap 6: berkas ini disalin ke
rem %APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\vaultd-autostart.cmd
rem Matikan: hapus berkas itu (layanan yang sedang jalan dimatikan stop-vaultd.cmd).
start "" /min "D:\tools\work\Vault-Keeper\rust\vaultd\start-vaultd.cmd"
