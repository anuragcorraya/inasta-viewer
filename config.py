# config.py - insta-tg-bot er setting file

# Telegram Bot Token (BotFather theke nawa - https://t.me/BotFather)
TELEGRAM_BOT_TOKEN = "8862154915:AAFxVa4qU6bxTMrneAJ8n_8zdt7R2Q4B7Dg"

# Apnar Instagram username (default / example)
# Multi-account holeo ei field change korar dorkar NEI -
# Telegram chat e jekono account er creds diye login kora jabe.
INSTA_USERNAME = "honeycorraya"

# Password ei config e boshanor dorkar NEI!
# Telegram bot e chat kore ei format e message pathalei login hobe:
#
#   honeycorraya : amar_password_here
#
# 2FA / challenge code lagle bot bole dibe, code pathailei login sesh.
INSTA_PASSWORD = ""

# Default target account (normally nijer account)
TARGET_USERNAME = "honeycorraya"

# ALLOWED_USER_IDS = [] mane je keu ei bot use korte parbe.
# Sudhu nijer jonno restrict korte chaile apnar Telegram numeric user id
# ei list e add kore din, e.g. ALLOWED_USER_IDS = [123456789]
# (nijer id jante: https://t.me/userinfobot)
ALLOWED_USER_IDS = []

# Session password-protect korte chaile (optional) True korte paren
SESSION_ENCRYPTION_PASSWORD = None

# ------- Nicher gulo normally change korte hoy na -------

SESSION_DIR = "session"
SESSION_PREFIX = "ig_settings_"

# Instagram request delay (seconds) - ban theke bachar jonno
REQUEST_DELAY = 2.0

MEDIA_PAGE = 3          # ek page e koyta media dekhabe
LIST_PAGE = 30          # followers/following list page size
MEDIA_FETCH = 30        # total koyta media nibe
STORY_LIMIT = 15        # kitna story
HIGHLIGHT_ITEM_LIMIT = 50
FOLLOWERS_LIMIT = 300   # koto jon follower/following dekhabe
DOWNLOAD_TIMEOUT = 300

REQUEST_KWARGS_TIMEOUT = 30  # Telegram bot er HTTP timeout (seconds)
