@echo off
title HBL-Finder v6
cd /d "%~dp0"
color 0E
set PY=
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY where python >nul 2>&1 && set PY=python
if not defined PY where py >nul 2>&1 && set PY=py
if not defined PY (cls & echo. & echo   [!] Python nahi mila. & echo. & pause & exit)

:MENU
cls
echo.
echo  ================================================
echo    HBL-FINDER v6  -  Trend + Cash Quality
echo  ================================================
echo   NAYA: 5-saal trend + CFO/PAT cash check
echo  ================================================
echo.
echo   [5]  Install libraries    ^<-- PEHLI BAAR
echo.
echo   [2]  FRESH scan + PDF     ^<-- ROZ YE
echo   [3]  Poora scan + PDF
echo   [1]  Result Calendar
echo   [6]  Sirf PDF
echo.
echo   [7]  Entry/Exit Calculator
echo   [8]  Journal
echo   [9]  Peak/Trough
echo.
echo   [4]  Verify (3 mahine baad)
echo   [0]  Bahar niklo
echo.
set /p ch="  Number dabao: "
set MK=0
if "%ch%"=="1" set CMD=--tickers universe_1000.txt --calendar
if "%ch%"=="2" (set CMD=--tickers universe_1000.txt --fresh 15) & (set MK=1)
if "%ch%"=="3" (set CMD=--tickers universe_1000.txt) & (set MK=1)
if "%ch%"=="4" set CMD=--verify
if "%ch%"=="5" goto INSTALL
if "%ch%"=="6" goto ONLYPDF
if "%ch%"=="7" goto CALC
if "%ch%"=="8" goto JOURNAL
if "%ch%"=="9" goto PEAK
if "%ch%"=="0" exit
if "%ch%"=="" goto MENU
cls & echo. & echo  Scan chalu... (v6 zyada data laata hai - 12-18 min) & echo.
%PY% hbl_finder_v6.py %CMD%
if errorlevel 1 (echo. & echo  [!] "No module" aaye to [5] dabao. & echo. & pause & goto MENU)
if "%MK%"=="1" (echo. & echo  PDF ban rahi hai... & echo. & %PY% make_pdf_report.py --top 10)
echo. & echo   Ho gaya! HTML + PDF isi folder me. & echo. & pause & goto MENU

:CALC
cls & echo. & set /p tk="  Stock: " & set /p cap="  Capital: "
echo. & %PY% entry_exit_calc.py %tk% --capital %cap% & echo. & pause & goto MENU

:JOURNAL
cls & echo. & echo   [a] Add  [b] List  [c] Review & echo.
set /p j="  Chuno (a/b/c): "
if "%j%"=="b" (%PY% journal.py list & echo. & pause & goto MENU)
if "%j%"=="c" (%PY% journal.py review & echo. & pause & goto MENU)
cls & echo. & set /p tk="  Stock: " & set /p ac="  Faisla (BUY/SKIP/WATCH): " & set /p sc="  Score: " & set /p pr="  Price: " & set /p wy="  WAJAH: "
%PY% journal.py add %tk% --action %ac% --score %sc% --price %pr% --why "%wy%" & echo. & pause & goto MENU

:PEAK
cls & echo. & set /p tk="  Stock: " & echo. & %PY% peak_trough.py %tk% & echo. & pause & goto MENU

:ONLYPDF
cls & echo. & %PY% make_pdf_report.py --top 10 & echo. & pause & goto MENU

:INSTALL
cls & echo. & echo  Libraries install... (2-3 min) & echo.
%PY% -m pip install --upgrade pip
%PY% -m pip install --upgrade yfinance pandas reportlab
echo. & echo   Ho gaya! Ab [2] dabao. & echo. & pause & goto MENU
