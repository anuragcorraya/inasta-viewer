#!/data/data/com.termux/files/usr/bin/bash
# insta-tg-bot - Termux setup script
# Run: bash setup.sh

set -e

echo "=============================="
echo "  insta-tg-bot SETUP"
echo "=============================="

echo "[*] Updating packages..."
pkg update -y && pkg upgrade -y

echo "[*] Installing python + git..."
pkg install -y python python-pip git ffmpeg libjpeg-turbo libxml2 libxslt

echo "[*] Installing pip packages..."
pip install --upgrade pip
pip install python-telegram-bot==22.8 instagrapi==2.16.25

echo "[*] config.py check..."
if grep -q "Paste_Your_Bot_Token_Here" config.py; then
    echo "    -> config.py khulun ar TELEGRAM_BOT_TOKEN boshan"
    echo "       (nano config.py)"
else
    echo "    -> Token already set in config.py. OK!"
fi

echo ""
echo "=============================="
echo "  SETUP DONE!"
echo ""
echo "  Ekhn just ekta kaz:"
echo ""
echo "  1) bash run.sh"
echo ""
echo "  Token already config.py te set kora ache."
echo "  Password config.py te DITE HOBE NA -"
echo "  Telegram bot e chat kore likhun:"
echo "      username : password"
echo "  (jaemon: honeycorraya : amar_password)"
echo ""
echo "  2FA/challenge code lagle bot code chabe,"
echo "  code pathailei login sesh hobe (session save hoy)."
echo "=============================="
