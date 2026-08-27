@echo off
REM Change directory to workspace root
cd /d "C:\Users\antov\Developer\AuctionsScrapping"

REM Create logs directory if it does not exist
if not exist "logs" mkdir logs

echo ======================================================== >> logs\daily_runner.log
echo BOE Auction Tracker Daily Run Started: %date% %time% >> logs\daily_runner.log
echo ======================================================== >> logs\daily_runner.log

REM Run the main pipeline using the virtual environment
.venv\Scripts\python.exe main.py >> logs\daily_runner.log 2>&1

echo BOE Auction Tracker Daily Run Finished: %date% %time% >> logs\daily_runner.log
echo. >> logs\daily_runner.log
