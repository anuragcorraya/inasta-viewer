# bot.py - insta-tg-bot main bot
# Termux e: bash run.sh
#
# Login system:
#   Telegram chat e "username : password" format e message pathan
#   (jaemon: honeycorraya : amar_password)
#   2FA/challenge code lagle bot code chabe, code pathailei login sesh.
#   Notun account e login korle bot automatically account switch kore.
#
# ⚠️ Sudhu NIJER account use korben. Onno karo account e login korar
#    chesta korle Instagram lock/ban kore dey!
# ⚠️ Password message Telegram theke auto-delete hoy (private chat e).

import asyncio
import logging
import re
import shutil
import sys
import zipfile
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import config
from insta_manager import InstaManager

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger(__name__)

DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)

insta = InstaManager()

# Per-chat cache
CHATS = {}

# "username : password" format detector
LOGIN_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._]{1,29})\s*:\s*(.+?)\s*$")


# ---------------------------------------------------------------- helpers

def is_authed(user_id):
    if not config.ALLOWED_USER_IDS:
        return True
    return user_id in config.ALLOWED_USER_IDS


def icon_for(mtype):
    return {1: "📷", 2: "🎥", 8: "🖼️"}.get(mtype, "📄")


def repo(chat_id, key, default=None):
    CHATS.setdefault(chat_id, {})
    return CHATS[chat_id].setdefault(key, default)


async def run_insta(func, *args, **kwargs):
    """instagrapi (sync) ke async thread e chalao - bot block kore na."""
    return await asyncio.to_thread(func, *args, **kwargs)


def cb(text, data):
    return InlineKeyboardButton(text, callback_data=data)


def active_label(chat_id):
    """Caption/message e active account er username."""
    return insta.active_user(chat_id) or config.TARGET_USERNAME


def main_menu_kb():
    kb = [
        [cb("📸 Photos", "photos"), cb("🎞️ Stories", "stories")],
        [cb("⭐ Highlights", "highlights"), cb("👤 Profile", "profile")],
        [cb("🧑‍🤝‍🧑 Followers", "followers"), cb("👥 Following", "following")],
        [cb("🔄 Account switch", "relogin")],
    ]
    return InlineKeyboardMarkup(kb)


def page_kb(action, page, total_pages):
    row = []
    if page > 0:
        row.append(cb("◀️", f"{action}_{page-1}"))
    row.append(cb(f"{page+1}/{total_pages}", "menu"))
    if page < total_pages - 1:
        row.append(cb("▶️", f"{action}_{page+1}"))
    return InlineKeyboardMarkup([row])


def login_help_text():
    return (
        "🔑 *Instagram login*\n\n"
        "Telegram chat e ei format e message pathan:\n\n"
        "`username : password`\n\n"
        "jaemon:\n"
        "`honeycorraya : amar_password`\n\n"
        "💡 Sudhu password er jaigai apnar password likhun. "
        "Spacing na thakleo cholbe (`honeycorraya:pass`).\n\n"
        "• 2FA (verification code) lagle bot code chabe — code pathailei hobe.\n"
        "• Challenge/checkpoint lagleo code pathate hobe.\n"
        "• Notun account e jaite chaile ager moto `username : password` "
        "pathalei account switch hoye jabe.\n\n"
        "⚠️ Sudhu NIJER account diye login korben!"
    )


# ---------------------------------------------------------------- send helpers

async def send_tmp_file(update: Update, context: ContextTypes.DEFAULT_TYPE, path, media_type, caption="", is_story=False, highlight_title=""):
    p = Path(path)
    final_caption = (caption or "")[:1024]
    chat_id = update.effective_chat.id
    try:
        if media_type == 1:
            await context.bot.send_chat_action(chat_id, ChatAction.UPLOAD_PHOTO)
            with open(p, "rb") as f:
                await context.bot.send_photo(chat_id, f, caption=final_caption)
        elif media_type == 2:
            await context.bot.send_chat_action(chat_id, ChatAction.UPLOAD_VIDEO)
            with open(p, "rb") as f:
                await context.bot.send_video(chat_id, f, caption=final_caption)
        elif p.is_dir():
            # album - zip kore document hishebe pathano
            zpath = DOWNLOAD_DIR / (p.name + ".zip")
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
                for mf in sorted(p.iterdir()):
                    zf.write(mf, arcname=mf.name)
            with open(zpath, "rb") as f:
                await context.bot.send_document(chat_id, f, filename=zpath.name, caption=final_caption)
            zpath.unlink(missing_ok=True)
            shutil.rmtree(p, ignore_errors=True)
        else:
            with open(p, "rb") as f:
                await context.bot.send_document(chat_id, f, filename=p.name, caption=final_caption)
        if p.is_file():
            p.unlink(missing_ok=True)
    except Exception as e:
        await update.effective_message.reply_text(f"❌ File pathate problem: {e}")
        log.exception("send failed")


# ---------------------------------------------------------------- commands

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authed(update.effective_user.id):
        await update.message.reply_text("⛔ Apnar ei bot use korar allow nei.")
        return
    chat_id = update.effective_chat.id
    user = insta.active_user(chat_id)
    if user:
        intro = (
            f"👋 Dhaka jacche, *{update.effective_user.first_name}*!\n"
            f"✅ Active account: *@{user}*\n\n"
            "Menu theke nijer account er sob data dekhte paren 👇"
        )
    else:
        intro = (
            f"👋 Dhaka jacche, *{update.effective_user.first_name}*!\n"
            "🔑 Age login korun!\n\n"
            "Chat e ei format e message pathan:\n\n"
            "`username : password`\n\n"
            "jaemon: `honeycorraya : amar_password`\n\n"
            "Login hole menu use korte parben 👇"
        )
    await update.message.reply_text(
        intro,
        parse_mode="Markdown",
        reply_markup=main_menu_kb(),
    )


async def prompt_login(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message or update.message
    try:
        await msg.reply_text(login_help_text(), parse_mode="Markdown")
    except Exception as e:
        log.exception("prompt_login")
        await msg.reply_text(f"❌ {e}")


async def cmd_login(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authed(update.effective_user.id):
        return
    await prompt_login(update, context)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 *insta-tg-bot*\n\n"
        "`/start` - main menu\n"
        "`/login` - login / account switch\n"
        "`/help` - ei message\n\n"
        "🔑 *Login:*\n"
        "`username : password` format e message pathan "
        "(jaemon: `honeycorraya : amar_password`).\n\n"
        "• 2FA code lagle pathan (6-digit)\n"
        "• Challenge code lagleo pathan\n"
        "• Notun account e `username : password` pathalei switch hoy\n\n"
        "Menu button gulo theke sob data dekhun.",
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------- text handler (login)

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = (update.message.text or "").strip()

    if not is_authed(update.effective_user.id):
        await update.message.reply_text("⛔ Apnar ei bot use korar allow nei.")
        return

    # 1) 2FA / challenge code awaiting
    if insta.has_pending(chat_id):
        msg = await update.message.reply_text("⏳ Verify hocche...")
        try:
            status, resp = await asyncio.to_thread(insta.verify_code, chat_id, text)
        except Exception as e:
            log.exception("verify_code")
            await msg.edit_text(f"❌ {type(e).__name__}: {e}")
            return
        kb = main_menu_kb() if status == "ok" else None
        await msg.edit_text(resp, parse_mode="Markdown", reply_markup=kb)
        return

    # 2) "username : password" login format
    m = LOGIN_RE.match(text)
    if not m:
        return  # onno kichu ignore koro

    username, password = m.group(1), m.group(2)
    loading = await update.message.reply_text(f"⏳ *@{username}* e login hocche...")

    # password message delete koro (private chat e)
    try:
        await update.message.delete()
    except Exception:
        await context.bot.send_message(
            chat_id,
            "⚠️ Password message ta auto-delete korte parini! "
            "Telegram theke manually delete kore din.",
        )

    try:
        status, resp = await asyncio.to_thread(
            insta.login_text, chat_id, username, password
        )
    except Exception as e:
        log.exception("login_text")
        await loading.edit_text(f"❌ {type(e).__name__}: {e}")
        return

    if status == "ok":
        await loading.edit_text(resp, parse_mode="Markdown", reply_markup=main_menu_kb())
    else:
        await loading.edit_text(resp, parse_mode="Markdown")


# ---------------------------------------------------------------- menu actions

async def action_photos(update, context, page=0):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    msg = await update.effective_message.reply_text("⏳ Posts load hocche...")
    try:
        posts = await run_insta(insta.fetch_posts, chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Posts pawa jayni: {e}")
        log.exception("posts")
        return
    if not posts:
        await msg.edit_text("😕 Kono post nei (profile empty).")
        return
    repo(cid, "posts", posts)
    per = 5
    total = max(1, (len(posts) + per - 1) // per)
    page = min(page, total - 1)
    chunk = posts[page * per:(page + 1) * per]
    lines = []
    kb = []
    for i, p in enumerate(chunk, start=page * per + 1):
        lines.append(f"{i}. {icon_for(p['media_type'])} *{p['taken_at']}*\n   {p['caption'][:60] or '(no caption)'}")
        kb.append([cb(f"⬇️ Download #{i}", f"pdl_{i-1}")])
    kb.append([cb("◀️", f"pp_{page-1}") if page > 0 else cb("🏠", "menu"),
               cb(f"{page+1}/{total}", "menu"),
               cb("▶️", f"pp_{page+1}") if page < total - 1 else cb("🏠", "menu")])
    await msg.edit_text(f"📸 *Posts* (@{active_label(chat_id)})\n\n" + "\n\n".join(lines),
                        parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))


async def action_stories(update, context, page=0):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    msg = await update.effective_message.reply_text("⏳ Stories load hocche...")
    try:
        stories = await run_insta(insta.fetch_stories, chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Stories pawa jayni: {e}")
        log.exception("stories")
        return
    if not stories:
        await msg.edit_text("😕 Ekhon kono active story nei.")
        return
    repo(cid, "stories", stories)
    per = 5
    total = max(1, (len(stories) + per - 1) // per)
    page = min(page, total - 1)
    chunk = stories[page * per:(page + 1) * per]
    lines = []
    kb = []
    for i, s in enumerate(chunk, start=page * per + 1):
        lines.append(f"{i}. {icon_for(s['media_type'])} *{s['taken_at']}*")
        kb.append([cb(f"⬇️ Download #{i}", f"sdl_{i-1}")])
    kb.append(page_kb("sp", page, total))
    await msg.edit_text(f"🎞️ *Stories* (@{active_label(chat_id)})\n\n" + "\n".join(lines),
                        parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))


async def action_highlights(update, context):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    msg = await update.effective_message.reply_text("⏳ Highlights load hocche...")
    try:
        hls = await run_insta(insta.fetch_highlights, chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Highlights pawa jayni: {e}")
        log.exception("hl")
        return
    if not hls:
        await msg.edit_text("😕 Kono highlight nei.")
        return
    repo(cid, "hls", hls)
    kb = []
    for h in hls:
        kb.append([cb(f"{h['title']}  ({len(h['items'])} items)", f"hl_{h['id']}")])
    kb.append([cb("🏠 Menu", "menu")])
    await msg.edit_text("⭐ *Highlights*\n\nSelect korun:", parse_mode="Markdown",
                        reply_markup=InlineKeyboardMarkup(kb))


async def action_highlight_items(update, context, hl_id):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    hls = repo(cid, "hls", [])
    h = next((x for x in hls if x["id"] == hl_id), None)
    if h is None:
        await update.effective_message.reply_text("❌ Highlight khuje pai ni. Abar try korun.")
        return
    kb = []
    for i, it in enumerate(h["items"], start=1):
        kb.append([cb(f"{icon_for(it['media_type'])} Item #{i}", f"hdl_{hl_id}_{i-1}")])
    kb.append([cb("◀️ Back", "highlights"), cb("🏠 Menu", "menu")])
    await update.effective_message.reply_text(
        f"⭐ *{h['title']}* - {len(h['items'])} items\n\nSelect korun:",
        parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))


async def action_download_post(update, context, idx):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    posts = repo(cid, "posts", [])
    if idx >= len(posts):
        await update.effective_message.reply_text("❌ Index ta puraton. Abar posts load korun.")
        return
    p = posts[idx]
    msg = await update.effective_message.reply_text(f"⏳ Download hocche (post #{idx+1})...")
    try:
        path, m = await run_insta(insta.download_post, str(p["pk"]), chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Download fail: {e}")
        log.exception("dl post")
        return
    await send_tmp_file(update, context, path, p["media_type"],
                        caption=f"#{idx+1} | {p['taken_at']}\n{p['caption'][:100]}")
    await msg.delete()


async def action_download_story(update, context, idx):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    stories = repo(cid, "stories", [])
    if idx >= len(stories):
        await update.effective_message.reply_text("❌ Index ta puraton. Abar stories load korun.")
        return
    s = stories[idx]
    msg = await update.effective_message.reply_text(f"⏳ Story #{idx+1} download hocche...")
    try:
        path, m = await run_insta(insta.download_story, str(s["pk"]), chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Download fail: {e}")
        log.exception("dl story")
        return
    await send_tmp_file(update, context, path, s["media_type"], caption=f"🎞️ Story | {s['taken_at']}")
    await msg.delete()


async def action_download_highlight_item(update, context, hl_id, idx):
    chat_id = update.effective_chat.id
    msg = await update.effective_message.reply_text("⏳ Download hocche...")
    try:
        path, m = await run_insta(insta.download_highlight, hl_id, idx, chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Download fail: {e}")
        log.exception("dl hl")
        return
    await send_tmp_file(update, context, path, m.media_type,
                        caption=f"⭐ Highlight item #{idx+1}")
    await msg.delete()


async def action_followers(update, context, page=0, following=False):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    key = "following" if following else "followers"
    msg = await update.effective_message.reply_text("⏳ List load hocche (onek somoy lagte pare)...")
    try:
        if following:
            names, fulls = await run_insta(insta.fetch_following, chat_id=chat_id)
        else:
            names, fulls = await run_insta(insta.fetch_followers, chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ List pawa jayni: {e}")
        log.exception("flist")
        return
    if not names:
        await msg.edit_text("😕 List e keu nei.")
        return
    repo(cid, key, names)
    per = 20
    total = max(1, (len(names) + per - 1) // per)
    page = min(page, total - 1)
    chunk = names[page * per:(page + 1) * per]
    lines = [f"{i}. @{n}" for i, n in enumerate(chunk, start=page * per + 1)]
    kb = []
    kb.append([cb("📥 Save full list (.txt)", "flwsave" if not following else "fwgsave")])
    kb.append(page_kb("flw" if not following else "fwg", page, total))
    title = "Following" if following else "Followers"
    await msg.edit_text(
        f"🧑\u200d🤝\u200d🧑 *{title}* - {len(names)} jon (page {page+1}/{total})\n\n" + "\n".join(lines),
        parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))


async def action_save_list(update, context, following=False):
    chat_id = update.effective_chat.id
    cid = f"{chat_id}"
    key = "following" if following else "followers"
    names = repo(cid, key, [])
    if not names:
        await update.effective_message.reply_text("❌ Age list load korun.")
        return
    msg = await update.effective_message.reply_text("⏳ Full list load hocche (ek choto somoy)...")
    try:
        if following:
            names, _ = await run_insta(insta.fetch_following, None, config.FOLLOWERS_LIMIT * 10, chat_id=chat_id)
        else:
            names, _ = await run_insta(insta.fetch_followers, None, config.FOLLOWERS_LIMIT * 10, chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Full list pawa jayni: {e}")
        return
    u = active_label(chat_id)
    fname = DOWNLOAD_DIR / f"{u}_{key}_{len(names)}.txt"
    fname.write_text("\n".join(f"@{n}" for n in names), encoding="utf-8")
    await msg.delete()
    await context.bot.send_chat_action(cid, ChatAction.UPLOAD_DOCUMENT)
    with open(fname, "rb") as f:
        await context.bot.send_document(cid, f, filename=fname.name,
                                        caption=f"📄 {key} list ({len(names)} jon)")
    fname.unlink(missing_ok=True)


async def action_profile(update, context):
    chat_id = update.effective_chat.id
    msg = await update.effective_message.reply_text("⏳ Profile load hocche...")
    try:
        info = await run_insta(insta.get_user_info, chat_id=chat_id)
    except Exception as e:
        await msg.edit_text(f"❌ Profile pawa jayni: {e}")
        log.exception("profile")
        return
    txt = (
        f"👤 *@{info.username}*\n"
        f"📛 {info.full_name or '-'}\n"
        f"📝 {info.biography or '-'}\n"
        f"🔗 {info.external_url or '-'}\n\n"
        f"📷 Posts: {info.media_count}\n"
        f"🧑\u200d🤝\u200d🧑 Followers: {info.follower_count}\n"
        f"👥 Following: {info.following_count}\n"
        f"🔒 Private: {'Yes' if info.is_private else 'No'}\n\n"
        f"ID: {info.pk}"
    )
    kb = [[cb("🏠 Menu", "menu")]]
    try:
        if info.profile_pic_url:
            cl = insta.get_api_client(chat_id)
            p = await run_insta(cl.photo_download_by_url, info.profile_pic_url)
            await msg.delete()
            await send_tmp_file(update, context, p, 1, caption=txt)
            return
    except Exception as e:
        log.warning(f"dp fail {e}")
    await msg.edit_text(txt, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))


async def action_relogin(update, context):
    await prompt_login(update, context)


# ---------------------------------------------------------------- callback router

async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authed(update.effective_user.id):
        await update.callback_query.answer("⛔ Allow nei", show_alert=True)
        return
    q = update.callback_query
    await q.answer()
    data = q.data
    cid = update.effective_chat.id

    # Login chara kichu action cholbe na (menu/relogin chara)
    if data not in ("menu", "relogin") and not insta.is_logged_in(cid):
        await q.message.reply_text(
            "🔑 Login hoyni! Chat e `username : password` format e "
            "message pathan, tarpori menu use korte parben.",
            parse_mode="Markdown",
        )
        return

    try:
        if data == "menu":
            user = insta.active_user(cid)
            header = f"📋 *Main Menu*\n\nActive: *@{user}*\n\nSelect korun 👇" if user else "📋 *Main Menu*\n\nSelect korun 👇"
            await q.edit_message_text(header, parse_mode="Markdown",
                                      reply_markup=main_menu_kb())
        elif data == "photos":
            await action_photos(update, context)
        elif data.startswith("pp_"):
            await action_photos(update, context, page=int(data.split("_")[1]))
        elif data.startswith("pdl_"):
            await action_download_post(update, context, int(data.split("_")[1]))
        elif data == "stories":
            await action_stories(update, context)
        elif data.startswith("sp_"):
            await action_stories(update, context, page=int(data.split("_")[1]))
        elif data.startswith("sdl_"):
            await action_download_story(update, context, int(data.split("_")[1]))
        elif data == "highlights":
            await action_highlights(update, context)
        elif data.startswith("hl_"):
            await action_highlight_items(update, context, data.split("_")[1])
        elif data.startswith("hdl_"):
            parts = data.split("_")
            await action_download_highlight_item(update, context, parts[1], int(parts[2]))
        elif data == "followers":
            await action_followers(update, context)
        elif data.startswith("flw_") and not data.startswith("flwsave"):
            await action_followers(update, context, page=int(data.split("_")[1]))
        elif data == "flwsave":
            await action_save_list(update, context, following=False)
        elif data == "following":
            await action_followers(update, context, following=True)
        elif data.startswith("fwg_"):
            await action_followers(update, context, page=int(data.split("_")[1]), following=True)
        elif data == "fwgsave":
            await action_save_list(update, context, following=True)
        elif data == "profile":
            await action_profile(update, context)
        elif data == "relogin":
            await action_relogin(update, context)
        else:
            await q.message.reply_text("❓ Unknown command")
    except Exception as e:
        log.exception("callback error")
        try:
            await q.message.reply_text(f"❌ Kichu ekta vul hoyeche: {e}")
        except Exception:
            pass


# ---------------------------------------------------------------- main

def main():
    if not config.TELEGRAM_BOT_TOKEN or config.TELEGRAM_BOT_TOKEN.startswith("Paste"):
        print("=" * 50)
        print("[!] config.py e TELEGRAM_BOT_TOKEN bosano hoyni!")
        print("    BotFather (https://t.me/BotFather) theke token nin,")
        print("    config.py te paste korun.")
        print("=" * 50)
        sys.exit(1)

    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("login", cmd_login))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(CallbackQueryHandler(on_callback))
    print("[*] Bot chalche... Ctrl+C diye bandho korben.")
    print("[*] Login: chat e 'username : password' pathan (jaemon: a_username : amar_password)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
