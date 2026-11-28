@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo 正在啟動 GOLDIE 桌面寵物...
start "" pythonw main.py
exit
