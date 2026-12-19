@echo off
setlocal
set ROOT=%~dp0..
set PYTHONPATH=%ROOT%\src
python "%ROOT%\scripts\find_clips.py" %*
