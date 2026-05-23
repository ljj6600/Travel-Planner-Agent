@echo off
setlocal enabledelayedexpansion

:: ============================================================
::  🧳 智能旅行规划 Agent — Windows CLI 入口
::  使用前可设置环境变量自定义路径：
::    set TRAVEL_PLANNER_PYTHON=D:\python39\python.exe
::    set TRAVEL_PLANNER_NODE=D:\nodejs\node.exe
:: ============================================================

:: 优先读取环境变量，无则使用默认值
if not defined TRAVEL_PLANNER_PYTHON set TRAVEL_PLANNER_PYTHON=S:/anaconda3/envs/yolo/python.exe
if not defined TRAVEL_PLANNER_NODE set TRAVEL_PLANNER_NODE=node

set PYTHON=%TRAVEL_PLANNER_PYTHON%
set NODE=%TRAVEL_PLANNER_NODE%

:: 架构已迁移 — engine.main 已废弃
echo ========================================================
echo   🧳 架构已迁移至 MCP/AI Agent
echo   旧版 engine.main 已废弃，请改用 tools/ 中的模块
echo   或通过 MCP 服务调用（参见 README.md）
echo ========================================================
exit /b 0
