@echo off
setlocal
cd /d "%~dp0"

if not exist .venv (
    py -3.7 -m venv .venv
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip install "C:\Users\User\Downloads\CARLA_0.9.15\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.15-cp37-cp37m-win_amd64.whl"

python scripts/check_environment.py
if errorlevel 1 (
    echo Environment check failed.
    exit /b 1
)

python -m pytest -q
if errorlevel 1 (
    echo Unit tests failed.
    exit /b 1
)

start "CARLA" "C:\Users\User\Downloads\CARLA_0.9.15\WindowsNoEditor\CarlaUE4.exe" -windowed -quality-level=Low -carla-rpc-port=2000

timeout /t 20 /nobreak >nul
python scripts/test_carla_connection.py
if errorlevel 1 (
    echo CARLA server did not become ready on 127.0.0.1:2000.
    exit /b 1
)

python scripts/test_llm.py
if errorlevel 1 (
    echo Ollama / Llama validation failed.
    exit /b 1
)

python scripts/run_experiment.py --method all --runs 5 --seed 42
