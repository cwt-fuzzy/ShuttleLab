@echo off
cd /d "%~dp0"
for %%F in (ShuttleLab_V2_*.html) do start "" "%%F"
