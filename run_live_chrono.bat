@echo off
rem Opens the live Chrono (VSG) window with the "chrono" conda env. Extra arguments go to live_chrono.py,
rem e.g.  run_live_chrono.bat brake_drag 0.6 --cam machine --xray 0.3
cd /d "%~dp0"
set "ENVDIR=%USERPROFILE%\miniconda3\envs\chrono"
if not exist "%ENVDIR%\python.exe" set "ENVDIR=%USERPROFILE%\miniforge3\envs\chrono"
set "PATH=%ENVDIR%;%ENVDIR%\Library\bin;%ENVDIR%\Library\mingw-w64\bin;%ENVDIR%\Library\usr\bin;%PATH%"
"%ENVDIR%\python.exe" live_chrono.py %*
