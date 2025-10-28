@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM =======================================================
REM Run one or all scenario JSONs with friendly prefixes
REM - If you pass an argument: runs that single JSON
REM - If no argument: runs ALL *.json in scenarios\
REM - Output prefixes use the scenario JSON's "name"
REM   (fallback: Title Case from file name) + " - "
REM =======================================================

REM ---- Config (env-overridable) ----
if not defined YEARS set YEARS=10
if not defined REPS set REPS=3
if not defined START_YEAR set START_YEAR=2020
if not defined SEED set SEED=2025
if not defined FAST_MC_N set FAST_MC_N=80
if not defined DOCTORS_SAMPLE set DOCTORS_SAMPLE=1500
if not defined CORP_SAMPLE set CORP_SAMPLE=400

set "PY_EXE=python"
set "SCEN_DIR=scenarios"
set "DATA_DIR=data"

REM ---- Activate venv if present ----
if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
)

REM ---- Validate inputs ----
if not exist "%DATA_DIR%\synthetic_doctors.csv"        ( echo [ERROR] Missing %DATA_DIR%\synthetic_doctors.csv & exit /b 1 )
if not exist "%DATA_DIR%\synthetic_corporate_aug.csv"  ( echo [ERROR] Missing %DATA_DIR%\synthetic_corporate_aug.csv & exit /b 1 )
if not exist "%DATA_DIR%\tunisia economic.csv"         ( echo [ERROR] Missing %DATA_DIR%\tunisia economic.csv & exit /b 1 )
if not exist "%SCEN_DIR%"                              ( echo [ERROR] Missing %SCEN_DIR%\ folder & exit /b 1 )

REM ---- Make dev-sampled copies (deterministic top-N; fast) ----
set "DOCTORS=%DATA_DIR%\synthetic_doctors.csv"
set "CORP=%DATA_DIR%\synthetic_corporate_aug.csv"
set "DOCTORS_DEV=%DATA_DIR%\synthetic_doctors_dev.csv"
set "CORP_DEV=%DATA_DIR%\synthetic_corporate_aug_dev.csv"

powershell -NoProfile -Command ^
  "$in='%DOCTORS%'; $out='%DOCTORS_DEV%'; $n=%DOCTORS_SAMPLE%; " ^
  "$c=Get-Content $in; if(-not $c){ exit 1 }; " ^
  "$header=$c[0]; $rows=$c[1..($c.Length-1)]; " ^
  "$take=[Math]::Min($n, $rows.Count); " ^
  "$header | Set-Content $out; if($take -gt 0){ $rows[0..($take-1)] | Add-Content $out }" || (echo [ERROR] Failed doctors sample & exit /b 1)

powershell -NoProfile -Command ^
  "$in='%CORP%'; $out='%CORP_DEV%'; $n=%CORP_SAMPLE%; " ^
  "$c=Get-Content $in; if(-not $c){ exit 1 }; " ^
  "$header=$c[0]; $rows=$c[1..($c.Length-1)]; " ^
  "$take=[Math]::Min($n, $rows.Count); " ^
  "$header | Set-Content $out; if($take -gt 0){ $rows[0..($take-1)] | Add-Content $out }" || (echo [ERROR] Failed corp sample & exit /b 1)

echo.
echo [DEV] FAST_MC_N=%FAST_MC_N%  YEARS=%YEARS%  REPS=%REPS%  START_YEAR=%START_YEAR%  SEED=%SEED%
echo [DEV] Samples: doctors=%DOCTORS_SAMPLE%  corporate=%CORP_SAMPLE%
echo.

REM ---- If an argument is given, run that scenario only ----
if not "%~1"=="" (
  if not exist "%~1" (
    echo [ERROR] Scenario not found: %~1
    exit /b 1
  )
  call :run_one "%~1"
  goto :done
)

REM ---- Otherwise, run ALL scenarios\*.json ----
set "found_any=0"
for %%F in ("%SCEN_DIR%\*.json") do (
  set "found_any=1"
  call :run_one "%%~fF"
  if errorlevel 1 (
    echo [ERROR] Stopping due to failure.
    exit /b 1
  )
)

if "%found_any%"=="0" (
  echo [ERROR] No scenario JSON files found in %SCEN_DIR%\
  exit /b 1
)

:done
echo.
echo [OK] Finished scenario runs.
exit /b 0

REM =======================================================
REM Function: run_one  (param1 = full path to scenario json)
REM =======================================================
:run_one
setlocal
set "SCEN=%~1"

REM Build friendly prefix from JSON "name" (fallback to Title Case from file name)
for /f "usebackq delims=" %%N in (`
  powershell -NoProfile -Command ^
    "try{$raw=Get-Content -Raw '%SCEN%'; $d=$raw | ConvertFrom-Json}catch{}; " ^
    "if($d -and $d.name -and ($d.name -is [string]) -and $d.name.Trim().Length -gt 0) { $n=$d.name.Trim() } " ^
    "else { $stem=[System.IO.Path]::GetFileNameWithoutExtension('%SCEN%'); $s=$stem -replace '_',' ' -replace '-',' '; if($s -match '^(scenarios?|scenario)\s+'){$s=$s.Substring($matches[0].Length)}; $n=(Get-Culture).TextInfo.ToTitleCase($s.ToLower()); if([string]::IsNullOrWhiteSpace($n)){$n='Custom Scenario'} } " ^
    "Write-Output ($n + ' - ')"`) do set "PREFIX=%%N"

echo === %SCEN% -> !PREFIX! ===

REM Export FAST_MC_N so Python caps inner Monte Carlo loops
set "FAST_MC_N=%FAST_MC_N%"

%PY_EXE% run.py ^
  --scenario "%SCEN%" ^
  --corp_csv "%CORP_DEV%" ^
  --doctors_csv "%DOCTORS_DEV%" ^
  --years %YEARS% ^
  --start_year %START_YEAR% ^
  --seed %SEED% ^
  --replications %REPS% ^
  --out_prefix "!PREFIX!"

set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  endlocal & set "RC=%RC%" & exit /b %RC%
)

endlocal & exit /b 0
