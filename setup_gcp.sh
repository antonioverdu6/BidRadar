#!/bin/bash
# Google Cloud Platform (GCP) Always Free Automated Setup Script for BOE Auction Tracker

echo "🚀 Starting BOE Auction Tracker setup on Google Cloud Platform..."

# 1. Update system & install required packages
sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-venv git curl sqlite3

# 2. Setup virtual environment and install Python packages
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 3. Create logs directory
mkdir -p logs

# 4. Create .env file if missing
if [ ! -f .env ]; then
    echo "⚠️ .env file missing. Creating .env file..."
    read -p "Enter GEMINI_API_KEY: " gemini_key
    read -p "Enter TELEGRAM_BOT_TOKEN: " bot_token
    read -p "Enter TELEGRAM_CHAT_ID: " chat_id

    cat <<EOF > .env
GEMINI_API_KEY=${gemini_key}
TELEGRAM_BOT_TOKEN=${bot_token}
TELEGRAM_CHAT_ID=${chat_id}
EOF
    echo "✅ .env file created."
fi

# 5. Create systemd service for 24/7 Telegram Bot Listener
WORKDIR=$(pwd)
CURRENT_USER=$(whoami)
SERVICE_FILE="/etc/systemd/system/boe_bot.service"

sudo bash -c "cat <<EOF > ${SERVICE_FILE}
[Unit]
Description=BOE Auction Tracker Telegram Bot Listener 24/7 (GCP)
After=network.target

[Service]
Type=simple
User=${CURRENT_USER}
WorkingDirectory=${WORKDIR}
ExecStart=${WORKDIR}/.venv/bin/python -m src.utils.bot_listener
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF"

sudo systemctl daemon-reload
sudo systemctl enable boe_bot.service
sudo systemctl restart boe_bot.service
echo "✅ 24/7 Telegram Bot systemd service (boe_bot.service) installed and started on Google Cloud!"

# 6. Configure Crontab for Daily 07:30 AM Execution
CRON_JOB="30 7 * * * cd ${WORKDIR} && ${WORKDIR}/.venv/bin/python main.py >> ${WORKDIR}/logs/cron.log 2>&1"
(crontab -l 2>/dev/null | grep -v "main.py"; echo "${CRON_JOB}") | crontab -
echo "✅ Daily 07:30 AM pipeline execution added to crontab!"

echo "🎉 All set! Your Google Cloud VM is now running BOE Auction Tracker 24/7!"
