@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 模型目录（不设也能跑，会自动在本目录下找 model_train）
set "QAGENT_MODEL_DIR=%~dp0model_train"

rem 规避 Anaconda 环境里多个 OpenMP 运行库冲突（OMP: Error #15）
set "KMP_DUPLICATE_LIB_OK=TRUE"

set "MODEL_PY="

rem 1) 开发机上的模型环境（仅当本机存在时使用）
if exist "C:\Users\wjq\.venv-bert-qt\Scripts\python.exe" (
    set "MODEL_PY=C:\Users\wjq\.venv-bert-qt\Scripts\python.exe"
    goto :launch
)

rem 2) 项目内虚拟环境（能 import streamlit 才用）
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -c "import streamlit" >nul 2>nul
    if not errorlevel 1 (
        set "MODEL_PY=%~dp0.venv\Scripts\python.exe"
        goto :launch
    )
    echo [warn] 检测到 .venv，但里面没有可用依赖，改用系统 Python。
)

rem 3) 环境变量指定的解释器
if defined QAGENT_PY if exist "%QAGENT_PY%" (
    set "MODEL_PY=%QAGENT_PY%"
    goto :launch
)

rem 4) 系统 Python
where python >nul 2>nul
if errorlevel 1 (
    echo [error] 没有找到 Python。请安装 Python 3.10 及以上版本，安装时勾选 Add Python to PATH。
    pause
    exit /b 1
)
set "MODEL_PY=python"

:launch
"%MODEL_PY%" -c "import streamlit" >nul 2>nul
if errorlevel 1 (
    echo [error] 当前 Python 没有安装项目依赖：%MODEL_PY%
    echo         请在本目录执行下面这条命令后重试：
    echo         "%MODEL_PY%" -m pip install -r requirements.txt
    pause
    exit /b 1
)

"%MODEL_PY%" -c "import torch, transformers" >nul 2>nul
if errorlevel 1 (
    echo [warn] 没装 torch / transformers：题型模型自动降级为规则引擎，其余功能正常。
    echo        需要模型功能请执行： "%MODEL_PY%" -m pip install torch transformers
)

echo [info] 使用解释器：%MODEL_PY%
"%MODEL_PY%" -m streamlit run questionnaire_app.py
pause
