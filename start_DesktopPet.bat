@echo off
rem 双击本文件即可启动 DesktopPet 桌宠（便携版，无需安装 Java）
rem 已在运行则直接退出，保证同一时间只有一只猫
tasklist /FI "IMAGENAME eq DesktopPet.exe" 2>NUL | find /I "DesktopPet.exe" >NUL
if not errorlevel 1 exit /b
cd /d "%~dp0tools\runner"
start "" "%~dp0tools\runner\DesktopPet.exe"
