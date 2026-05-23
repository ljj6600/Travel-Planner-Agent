@echo off
setlocal enabledelayedexpansion

if not defined TRAVEL_PLANNER_PYTHON set TRAVEL_PLANNER_PYTHON=S:/anaconda3/envs/yolo/python.exe

set PYTHON=%TRAVEL_PLANNER_PYTHON%
set SCRIPT_DIR=%~dp0

if "%1"=="" (
    echo 用法: travel-planner-tools.bat ^<subcommand^> [args...]
    echo.
    echo 子命令:
    echo   fetch-poi-list     --city ^<城市^> [--max-pois ^<N^>]
    echo   fetch-verify       --name ^<POI^> --city ^<城市^>
    echo   fetch-transport    --origin ^<出发^> --dest ^<到达^>
    echo   fetch-hotel        --city ^<城市^>
    echo   fetch-dining       --city ^<城市^>
    echo   fetch-weather      --city ^<城市^>
    echo   route-optimize     --stdin ^<JSON^> ^| --input ^<文件^>
    echo   budget-verify      --stdin ^<JSON^> ^| --input ^<文件^>
    exit /b 1
)

set SUBCOMMAND=%1
shift

if "%SUBCOMMAND%"=="fetch-poi-list" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.crawler.poi_finder import PoiFinder;import asyncio;args=dict(zip(sys.argv[1::2],sys.argv[2::2]));r=asyncio.run(PoiFinder().fetch_poi_list(args.get('--city',''),max_pois=int(args.get('--max-pois',15))));print(json.dumps({'pois':r,'source':'CLI','confidence':0.9},ensure_ascii=False))" %*
    goto :eof
)

if "%SUBCOMMAND%"=="fetch-verify" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.crawler.scenic import ScenicCrawler;import asyncio;args=dict(zip(sys.argv[1::2],sys.argv[2::2]));force='--force-refresh' in sys.argv;r=asyncio.run(ScenicCrawler(force_refresh=force).fetch(args.get('--name',''),city=args.get('--city','')));print(json.dumps(r,ensure_ascii=False))" %*
    goto :eof
)

if "%SUBCOMMAND%"=="fetch-transport" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.crawler.transport import TransportCrawler;import asyncio;args=dict(zip(sys.argv[1::2],sys.argv[2::2]));r=asyncio.run(TransportCrawler().fetch(args['--origin']+'→'+args['--dest']));print(json.dumps(r,ensure_ascii=False))" %*
    goto :eof
)

if "%SUBCOMMAND%"=="fetch-hotel" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.crawler.hotel import HotelCrawler;import asyncio;args=dict(zip(sys.argv[1::2],sys.argv[2::2]));r=asyncio.run(HotelCrawler().fetch(args['--city']));print(json.dumps(r,ensure_ascii=False))" %*
    goto :eof
)

if "%SUBCOMMAND%"=="fetch-dining" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.crawler.dining import DiningCrawler;import asyncio;args=dict(zip(sys.argv[1::2],sys.argv[2::2]));r=asyncio.run(DiningCrawler().fetch(args['--city']));print(json.dumps(r,ensure_ascii=False))" %*
    goto :eof
)

if "%SUBCOMMAND%"=="fetch-weather" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.crawler.weather import WeatherCrawler;import asyncio;args=dict(zip(sys.argv[1::2],sys.argv[2::2]));r=asyncio.run(WeatherCrawler().fetch(args['--city']));print(json.dumps(r,ensure_ascii=False))" %*
    goto :eof
)

if "%SUBCOMMAND%"=="route-optimize" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.planner import route_optimize;data=json.loads(sys.argv[sys.argv.index('--stdin')+1]) if '--stdin' in sys.argv else json.load(sys.stdin);r=route_optimize(data.get('poi_list',[]),max_poi_per_day=int(data.get('max_poi_per_day',8)));print(json.dumps(r,ensure_ascii=False))" %*
    goto :eof
)

if "%SUBCOMMAND%"=="budget-verify" (
    %PYTHON% -c "import sys,json;sys.path.insert(0,'%SCRIPT_DIR%');from tools.budget import budget_verify;data=json.loads(sys.argv[sys.argv.index('--stdin')+1]) if '--stdin' in sys.argv else json.load(sys.stdin);r=budget_verify(total_cost=data['total_cost'],max_budget=data['max_budget'],budget_type=data.get('budget_type','per_person'),items=data.get('items'));print(json.dumps(r,ensure_ascii=False))" %*
    goto :eof
)

echo 未知子命令: %SUBCOMMAND%
echo 可用子命令: fetch-poi-list fetch-verify fetch-transport fetch-hotel fetch-dining fetch-weather route-optimize budget-verify
exit /b 1
