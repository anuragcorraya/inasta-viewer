# insta_manager.py - Instagram API logic (instagrapi diye)
#
# Multi-account support:
#   Telegram bot e "username : password" format e message pathale
#   sei account e login hoy. Prottek account er session alada file e
#   save hoy: session/ig_settings_<username>.json
#
# Private account: nijer credentials diye login korlei nijer account
# er sob private data (post, story, highlight, follower, following) ashe.
# Onno karo account e login korar chesta korle Instagram lock kore dey!

import time
from pathlib import Path
from datetime import datetime

from instagrapi import Client
from instagrapi.exceptions import (
    ChallengeRequired,
    TwoFactorRequired,
    LoginRequired,
    BadCredentials,
)

import config

try:
    from instagrapi.mixins.challenge import ChallengeChoice  # noqa: F401
except ImportError:  # pragma: no cover
    ChallengeChoice = object


class InstaManager:
    def __init__(self):
        self.clients = {}            # username -> Client
        self.active = {}             # chat_id -> username (active account)
        self.pending = {}            # chat_id -> {"username","password","kind"}
        self._challenge_codes = {}   # username -> verification code
        self.session_dir = Path(config.SESSION_DIR)
        self.session_dir.mkdir(exist_ok=True)

    # ---------------- resolve helpers ----------------
    def _session_path(self, username):
        return self.session_dir / (config.SESSION_PREFIX + username + ".json")

    def _client(self, username):
        cl = self.clients.get(username)
        if cl is None:
            cl = Client()
            cl.delay_range = [1, 2]  # Instagram ban theke bachar jonno delay
            self.clients[username] = cl
        return cl

    def _resolve_username(self, chat_id):
        """Active account ba default target."""
        return self.active.get(chat_id) or config.TARGET_USERNAME

    def _client_for(self, chat_id, username=None):
        u = username or self._resolve_username(chat_id)
        return self._client(u)

    # ---------------- public state ----------------
    def active_user(self, chat_id):
        return self.active.get(chat_id)

    def is_logged_in(self, chat_id):
        return self.active.get(chat_id) is not None

    def has_pending(self, chat_id):
        return chat_id in self.pending

    def get_api_client(self, chat_id):
        """Active chat er instagrapi client (profile pic er jonno)."""
        return self._client_for(chat_id)

    # ---------------- login (chat based) ----------------
    def login_text(self, chat_id, username, password):
        """'username : password' diye login. Return: (status, message)
        status = ok | twofactor | challenge | error"""
        username = (username or "").strip().lower()
        if not username or not password:
            return "error", "❌ Format vul! `username : password` diye pathan."
        cl = self._client(username)
        session = self._session_path(username)

        try:
            # 1) purono session thakle seta diye login (2FA chara)
            if session.exists():
                try:
                    cl.load_settings(session)
                    cl.login(username, password, verification_code=None, relogin=False)
                    self._activate(chat_id, username, cl, session)
                    return "ok", (
                        f"✅ *@{username}* purono session theke login hoye geche "
                        f"(verification code chara)!"
                    )
                except (BadCredentials, LoginRequired) as e:
                    print(f"[!] @{username} session expire: {e}")
                except Exception as e:
                    print(f"[!] @{username} session load fail: {e}")

            # 2) fresh login
            cl.login(username, password, verification_code=None, relogin=True)
            self._activate(chat_id, username, cl, session)
            return "ok", f"✅ *@{username}* login successful! Full access pawa jacche 👇"

        except TwoFactorRequired:
            self.pending[chat_id] = {
                "username": username, "password": password, "kind": "twofactor",
            }
            return "twofactor", (
                f"📲 *@{username}* e 2-step verification (2FA) lagchhe!\n\n"
                "Authenticator app / SMS / email e 6-digit code asbe.\n"
                "Code ta ekhane pathan:"
            )
        except ChallengeRequired:
            self.pending[chat_id] = {
                "username": username, "password": password, "kind": "challenge",
            }
            return "challenge", (
                f"⚠️ *@{username}* e Instagram challenge (checkpoint) lagchhe.\n\n"
                "SMS/email e 6-digit code asbe — code ta ekhane pathan:"
            )
        except BadCredentials:
            return "error", "❌ Username ba password vul! `username : password` abar pathan."
        except Exception as e:
            print(f"[!] login error: {e}")
            return "error", f"❌ {type(e).__name__}: {e}"

    def verify_code(self, chat_id, code):
        """2FA/challenge code diye login sesh koro. Return: (status, message)
        status = ok | retry | error"""
        p = self.pending.get(chat_id)
        if not p:
            return "error", "❌ Kono pending login nei. `username : password` pathan."
        username, password, kind = p["username"], p["password"], p["kind"]
        code = str(code or "").strip()
        if not code:
            return "retry", "Code khali! 6-digit code ta pathan:"
        cl = self._client(username)
        session = self._session_path(username)

        try:
            if kind == "twofactor":
                cl.login(username, password, verification_code=code)
            else:  # challenge
                self._challenge_codes[username] = code
                cl.challenge_code_handler = self._challenge_handler
                cl.login(username, password, verification_code=None, relogin=True)
            self._activate(chat_id, username, cl, session)
            self._challenge_codes.pop(username, None)
            return "ok", f"✅ *@{username}* verified! Sob data access kora jacche 👇"
        except (TwoFactorRequired, ChallengeRequired):
            self._challenge_codes.pop(username, None)
            return "retry", (
                "⚠️ Code ta vul ba expire hoye geche.\n"
                "Abar notun 6-digit code pathan (30s pore thik kore):"
            )
        except Exception as e:
            print(f"[!] verify error: {e}")
            if kind == "challenge":
                self._challenge_codes.pop(username, None)
                return "retry", f"⚠️ Challenge solve holo na ({type(e).__name__}). Abar code pathan:"
            self.pending.pop(chat_id, None)
            return "error", f"❌ {type(e).__name__}: {e}"

    def _challenge_handler(self, username, choice):
        """instagrapi je code cai seta return kore. (username, choice) signature."""
        return self._challenge_codes.get(username) or False

    def _activate(self, chat_id, username, cl, session):
        self.active[chat_id] = username
        self.pending.pop(chat_id, None)
        cl.challenge_code_handler = None
        self._save_session(cl, session)
        try:
            cl.get_timeline_feed()  # session validate
        except Exception as e:
            print(f"[!] feed validate fail (ignore): {e}")
        print(f"[+] @{username} logged in (chat {chat_id}), session -> {session}")

    def _save_session(self, cl, session):
        try:
            cl.dump_settings(session)
            print(f"[+] Session -> {session}")
        except Exception as e:
            print(f"[!] Session save fail: {e}")

    # ---------------- request delay ----------------
    def _delay(self):
        time.sleep(config.REQUEST_DELAY)

    # ---------------- user ----------------
    def get_user_id(self, username=None, chat_id=None):
        u = username or self._resolve_username(chat_id)
        cl = self._client_for(chat_id, username)
        self._delay()
        info = cl.user_info_by_username(u)
        return info.pk

    def get_user_info(self, username=None, chat_id=None):
        u = username or self._resolve_username(chat_id)
        cl = self._client_for(chat_id, username)
        self._delay()
        return cl.user_info_by_username(u)

    # ---------------- posts ----------------
    def fetch_posts(self, username=None, limit=None, chat_id=None):
        """Latest post gulo return kore [{pk, media_type, caption, url, taken_at}]"""
        u = username or self._resolve_username(chat_id)
        limit = limit or config.MEDIA_FETCH
        user_id = self.get_user_id(u, chat_id)
        cl = self._client_for(chat_id, u)
        self._delay()
        medias = cl.user_medias(user_id, amount=limit)
        out = []
        for m in medias:
            out.append(
                {
                    "pk": str(m.pk),
                    "media_type": m.media_type,  # 1=photo 2=video 8=album
                    "caption": (m.caption_text or "")[:300],
                    "url": m.url,
                    "thumbnail": m.thumbnail_url,
                    "taken_at": datetime.fromtimestamp(
                        m.taken_at or time.time()
                    ).strftime("%d %b %Y %I:%M %p"),
                    "m": m,
                }
            )
        return out

    def download_post(self, media_pk, chat_id=None):
        """Post download. (path, media) return kore."""
        cl = self._client_for(chat_id)
        self._delay()
        m = cl.media_info(media_pk)
        if m.media_type == 1:
            p = cl.photo_download(m.pk)
        elif m.media_type == 2:
            p = cl.video_download(m.pk)
        elif m.media_type == 8:
            p = cl.album_download(m.pk)
        else:
            raise RuntimeError("Unknown media type")
        return p, m

    # ---------------- stories ----------------
    def fetch_stories(self, username=None, chat_id=None):
        u = username or self._resolve_username(chat_id)
        user_id = self.get_user_id(u, chat_id)
        cl = self._client_for(chat_id, u)
        self._delay()
        try:
            stories = cl.user_stories(user_id)
        except Exception as e:
            print(f"[!] Story fetch problem: {e}")
            return []
        out = []
        for s in stories:
            out.append(
                {
                    "pk": str(s.pk),
                    "media_type": s.media_type,
                    "taken_at": datetime.fromtimestamp(
                        s.taken_at or time.time()
                    ).strftime("%d %b %Y %I:%M %p"),
                    "url": s.url,
                    "s": s,
                }
            )
        return out[: config.STORY_LIMIT]

    def download_story(self, story_pk, chat_id=None):
        cl = self._client_for(chat_id)
        self._delay()
        m = cl.story_info(story_pk)
        if m.media_type == 1:
            return cl.photo_download_by_url(m.url), m
        if m.media_type == 2:
            return cl.video_download_by_url(m.url), m
        raise RuntimeError("Unknown story type")

    # ---------------- highlights ----------------
    def fetch_highlights(self, username=None, chat_id=None):
        u = username or self._resolve_username(chat_id)
        user_id = self.get_user_id(u, chat_id)
        cl = self._client_for(chat_id, u)
        self._delay()
        try:
            hls = cl.user_highlights(user_id)
        except Exception as e:
            print(f"[!] Highlight fetch problem: {e}")
            return []
        out = []
        for h in hls:
            items = []
            try:
                raw = cl.highlight_medias(h.pk, amount=config.HIGHLIGHT_ITEM_LIMIT)
                items = [{"pk": str(m.pk), "media_type": m.media_type} for m in raw]
            except Exception as e:
                print(f"[!] {h.title} highlight er item dekha jayni: {e}")
            out.append(
                {
                    "id": str(h.pk),
                    "title": h.title or "(no title)",
                    "cover": h.cover_url,
                    "items": items,
                }
            )
        return out

    def download_highlight(self, hl_pk, idx, chat_id=None):
        """Highlight er specific item download. (path, media) return kore."""
        cl = self._client_for(chat_id)
        self._delay()
        lst = cl.highlight_medias(hl_pk, amount=config.HIGHLIGHT_ITEM_LIMIT)
        if idx < 0 or idx >= len(lst):
            raise RuntimeError("Item index vul")
        m = lst[idx]
        if m.media_type == 1:
            return cl.photo_download(str(m.pk)), m
        if m.media_type == 2:
            return cl.video_download(str(m.pk)), m
        if m.media_type == 8:
            return cl.album_download(str(m.pk)), m
        raise RuntimeError("Unknown media")

    # ---------------- followers / following ----------------
    def fetch_followers(self, username=None, amount=None, chat_id=None):
        u = username or self._resolve_username(chat_id)
        amount = amount or config.FOLLOWERS_LIMIT
        user_id = self.get_user_id(u, chat_id)
        cl = self._client_for(chat_id, u)
        self._delay()
        users = {}
        maxretries = 4
        for attempt in range(maxretries):
            try:
                users = cl.user_followers(user_id, amount=amount)
                break
            except Exception as e:
                print(f"[!] Followers fetch fail ({attempt+1}/{maxretries}): {e}")
                time.sleep(5)
        names = []
        fulls = []
        for uid, uobj in users.items():
            names.append(uobj.username)
            fulls.append(uobj)
            if len(names) >= amount:
                break
        return names, fulls

    def fetch_following(self, username=None, amount=None, chat_id=None):
        u = username or self._resolve_username(chat_id)
        amount = amount or config.FOLLOWERS_LIMIT
        user_id = self.get_user_id(u, chat_id)
        cl = self._client_for(chat_id, u)
        self._delay()
        users = {}
        maxretries = 4
        for attempt in range(maxretries):
            try:
                users = cl.user_following(user_id, amount=amount)
                break
            except Exception as e:
                print(f"[!] Following fetch fail ({attempt+1}/{maxretries}): {e}")
                time.sleep(5)
        names = []
        fulls = []
        for uid, uobj in users.items():
            names.append(uobj.username)
            fulls.append(uobj)
            if len(names) >= amount:
                break
        return names, fulls
