@echo off
rem Chrome Native Messaging entry: forwards stdio to civit_helper\native_host.py (opens the window only).
"%USERPROFILE%\venvs\CivitHelper\Scripts\python.exe" "%~dp0..\civit_helper\native_host.py" %*
