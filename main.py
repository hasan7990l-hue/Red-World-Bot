import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ChatMemberUpdated
from groq import Groq
import time, json, os, io, re, html
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, TIT2, TPE1, error as ID3Error
from PIL import Image, ImageFilter
import base64

# ==========================================
# 1. الإعدادات الأساسية
# ==========================================
TELEGRAM_TOKEN = "8180650384:AAGh6dX7m6uYDrkK0HCZKRiJxVBTdx18tjY"
GROQ_API_KEY   = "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"
ADMIN_ID = 8456056018
CHANNEL_LINK = "https://t.me/Eror_7"
GROQ_MODEL = "llama-3.3-70b-versatile"
BOT_VERSION = "2.3.0"

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = Groq(api_key=GROQ_API_KEY)

CONFIG_FILE = "bot_config.json"
RIGHTS_CONFIG_FILE = "rights_config.json"
SETTINGS_FILE = "bot_settings.json"
BANNED_FILE = "banned_users.json"
CUSTOM_BTNS_FILE = "custom_buttons.json"
PUBLISH_CHANNELS_FILE = "publish_channels.json"

audio_edit_state, ad_builder_state = {}, {}
image_gen_state, video_gen_state, chat_state = {}, {}, {}
audio_cache, user_channels, stats, user_settings, pending_posts = {}, {}, {}, {}, {}
media_save_state, temp_messages = {}, {}
banned_users, custom_buttons, button_builder_state, content_step_state = {}, {}, {}, {}

default_bot_settings = {
    "contact_enabled": True, "notify_login": True, "notify_ban": True,
    "notify_promote": True, "notify_sub": True,
    "stats": {"total_logins": 0, "total_bans": 0, "total_promotes": 0, "total_subs": 0},
    "logged_users": []
}


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"channels": [], "media": {k: None for k in ["welcome", "create", "tools", "chat", "admin", "force_sub", "source", "ad_media"]}}


def save_config(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


config_data = load_config()
if "media" not in config_data:
    config_data["media"] = {}
for k in ["welcome", "create", "tools", "chat", "admin", "force_sub", "source", "ad_media"]:
    if k not in config_data["media"]:
        config_data["media"][k] = None


def load_json(file, default=None):
    if os.path.exists(file):
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    return default if default is not None else {}


def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


user_channels = load_json("user_channels.json")
stats = load_json("stats.json")
rights_config = load_json(RIGHTS_CONFIG_FILE)
banned_users = load_json(BANNED_FILE)
custom_buttons = load_json(CUSTOM_BTNS_FILE)
publish_channels = load_json(PUBLISH_CHANNELS_FILE, [])

bot_settings = load_json(SETTINGS_FILE, default_bot_settings.copy())
if "logged_users" not in bot_settings:
    bot_settings["logged_users"] = []
if "published_count" not in stats:
    stats["published_count"] = 0

MENU_TEXTS = {
    "main_menu": "<b>لوحة التحكم الرئيسية</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>مرحباً بك في مركز التحكم.</b>\n<b>اختر القسم المناسب من الأزرار أدناه.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "menu_create": "<b>استوديو المحتوى</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ إرسال صورة:</b> <b>لتصميم صورة مع عبارة.</b>\n<b>↺ إرسال فيديو:</b> <b>لتصميم فيديو مع عبارة.</b>\n<b>↺ إرسال متحركة:</b> <b>لتصميم GIF مع عبارة.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "menu_tools": "<b>أدوات النشر</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ إعلان ترويجي:</b> <b>لبناء إعلان.</b>\n<b>↺ حقوق النشر:</b> <b>لإضافة غلاف صوتي.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "start_chat_gaski": "<b>دردشة Gaski</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ أهلاً بك في العقل المدبر.</b>\n<b>↺ تحدث معي بحرية.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "start_ad_builder": "<b>بروتوكول الإعلان</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الخطوة 1/4: أرسل الكليشة (نص الإعلان) الآن.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "ad_media_type": "<b>اختيار نوع الوسائط</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الأنواع المتاحة:</b>\n<b>• صورة:</b> <b>إعلان بصورة + نص + أزرار.</b>\n<b>• فيديو:</b> <b>إعلان بفيديو + نص + أزرار.</b>\n<b>• تخطي الوسائط:</b> <b>إعلان نصي فقط بدون وسائط.</b>\n\n<b>↺ اختر النوع المناسب لإعلانك.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "start_audio_edit": "<b>ختم الحقوق</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ أرسل صورة الغلاف أولاً.</b>\n<b>↺ ثم أرسل ملف الصوت MP3.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "waiting_for_photo": "<b>في انتظار الصورة:</b>\n\n<b>↺ يرجى إرسال الصورة الآن.</b>",
    "waiting_for_video": "<b>في انتظار الفيديو:</b>\n\n<b>↺ يرجى إرسال الفيديو الآن.</b>",
    "waiting_for_animation": "<b>في انتظار المتحركة:</b>\n\n<b>↺ يرجى إرسال الصورة المتحركة (GIF) الآن.</b>",
    "welcome": "<b>بوابة عالم الأحمر</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>مرحباً بك في R W | Bot</b>\n\n<b>↺ تصميم المحتوى:</b> <b>صور وفيديوهات.</b>\n<b>↺ التوليد النصي:</b> <b>إعلانات وحقوق.</b>\n<b>↺ حماية القنوات:</b> <b>اشتراك إجباري.</b>\n<b>↺ دردشة مباشرة:</b> <b>مع الذكاء الاصطناعي.</b>\n\n<b>↺ اضغط على الزر أدناه للبدء.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "admin_panel": "<b>لوحة المطور</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الإحصائيات:</b> <b>أرقام البوت.</b>\n<b>↺ قنوات الاشتراك:</b> <b>إدارة القنوات.</b>\n<b>↺ الإعدادات:</b> <b>البوت والإشعارات.</b>\n<b>↺ الإذاعة:</b> <b>رسالة للجميع.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>"
}


def safe_delete(chat_id, message_id):
    try:
        bot.delete_message(chat_id, message_id)
    except:
        pass


def get_mention(user):
    name = html.escape(user.first_name or "User")
    return f"<a href='tg://user?id={user.id}'><b>{name}</b></a>"


def track_temp(uid, message_id):
    temp_messages.setdefault(uid, []).append(message_id)


def clear_temp(chat_id, uid):
    for mid in temp_messages.get(uid, []):
        safe_delete(chat_id, mid)
    temp_messages[uid] = []


def send_temp(chat_id, uid, text, markup=None, media_key=None, track=True):
    file_id = config_data.get("media", {}).get(media_key) if media_key else None
    sent = None
    if file_id:
        try:
            sent = bot.send_photo(chat_id, file_id, caption=text, reply_markup=markup, parse_mode='HTML')
        except:
            try:
                sent = bot.send_video(chat_id, file_id, caption=text, reply_markup=markup, parse_mode='HTML')
            except:
                pass
    if not sent:
        try:
            sent = bot.send_message(chat_id, text, reply_markup=markup, parse_mode='HTML')
        except:
            try:
                sent = bot.send_message(chat_id, re.sub(r'<[^>]+>', '', text), reply_markup=markup)
            except:
                return None
    if sent and track:
        track_temp(uid, sent.message_id)
    return sent


def send_or_edit(call, text, markup, media_key=None):
    uid = call.from_user.id
    chat_id = call.message.chat.id
    mid = call.message.message_id
    file_id = config_data.get("media", {}).get(media_key) if media_key else None
    try:
        if file_id:
            try:
                bot.edit_message_caption(chat_id=chat_id, message_id=mid, caption=text, reply_markup=markup, parse_mode='HTML')
                return call.message
            except:
                pass
        bot.edit_message_text(chat_id=chat_id, message_id=mid, text=text, reply_markup=markup, parse_mode='HTML')
        return call.message
    except:
        pass
    safe_delete(chat_id, mid)
    clear_temp(chat_id, uid)
    return send_temp(chat_id, uid, text, markup, media_key)


def format_ai_response(text):
    if not text:
        return ""
    text = html.escape(text)
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)
    return re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)


def send_admin_notification(user, action_type, custom_text):
    try:
        if getattr(user, 'is_bot', False) or not bot_settings.get(f"notify_{action_type}", True):
            return
        stat_key = {"login": "total_logins", "ban": "total_bans", "promote": "total_promotes", "sub": "total_subs"}.get(action_type, f"total_{action_type}s")
        bot_settings["stats"][stat_key] = bot_settings["stats"].get(stat_key, 0) + 1
        save_json(SETTINGS_FILE, bot_settings)
        markup = InlineKeyboardMarkup().add(InlineKeyboardButton(user.first_name or "User", url=f"tg://user?id={user.id}"))
        text = f"<b>{custom_text}</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الاسم:</b> {get_mention(user)}\n<b>↺ المعرف:</b> @{user.username if user.username else 'لا يوجد'}\n<b>↺ الآيدي:</b> <code>{user.id}</code>\n<b>↺ العدد الإجمالي:</b> <code>{bot_settings['stats'].get(stat_key, 0)}</code>"
        bot.send_message(ADMIN_ID, text, reply_markup=markup, parse_mode='HTML')
    except:
        pass


@bot.my_chat_member_handler()
def auto_verify_channel(message: ChatMemberUpdated):
    try:
        if message.new_chat_member.status != 'administrator':
            return
        chat_id, user_id, chat_title = message.chat.id, message.from_user.id, message.chat.title or "قناة"
        user_channels[str(user_id)] = str(chat_id)
        save_json("user_channels.json", user_channels)
        text = f"<b>تم التحقق التلقائي بنجاح ✅</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ القناة:</b> {html.escape(chat_title)}\n<b>↺ الآيدي:</b> <code>{chat_id}</code>\n\n<b>↺ تم ربط القناة بحسابك تلقائياً.</b>"
        bot.send_message(user_id, text, reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("العودة للقائمة", callback_data="main_menu")), parse_mode='HTML')
        send_admin_notification(message.from_user, "promote", "تم رفع البوت مشرفاً (تلقائي)")
    except:
        pass


@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    safe_delete(message.chat.id, message.message_id)
    clear_temp(message.chat.id, user_id)

    if str(user_id) in banned_users:
        return send_temp(message.chat.id, user_id, "<b>عذراً، أنت محظور.</b>")

    if str(user_id) not in bot_settings["logged_users"]:
        send_admin_notification(message.from_user, "login", "إشعار دخول جديد")
        bot_settings["logged_users"].append(str(user_id))
        save_json(SETTINGS_FILE, bot_settings)

    mention = get_mention(message.from_user)

    if user_id != ADMIN_ID and not check_subscription(user_id):
        markup = InlineKeyboardMarkup(row_width=1)
        for ch in config_data.get("channels", []):
            markup.add(InlineKeyboardButton(f"اشترك في {ch['name']}", url=f"https://t.me/{ch['id'].replace('@', '')}"))
        markup.add(InlineKeyboardButton("تحقق من الاشتراك", callback_data="check_sub"))
        return send_temp(message.chat.id, user_id, f"<b>بوابة مغلقة</b>\n\n<b>عذراً {mention}، يجب عليك الاشتراك أولاً.</b>", markup, media_key="force_sub")

    # ✅ الأزرار الجديدة: فتح النظام + المبرمج
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("فتح النظام الرئيسي 🚀", callback_data="main_menu"),
        InlineKeyboardButton("المبرمج 👨‍💻", url=f"tg://user?id={ADMIN_ID}")
    )

    # ✅ الكليشة البدائية الجديدة
    welcome_text = (
        f"<b>مرحباً بك {mention} في بوت RW</b>\n"
        f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
        f"<b>عالمك المخصص للخدمات المتميزة.</b>\n"
        f"<b>سريع • آمن • احترافي</b>\n\n"
        f"<b>اضغط على زر (فتح النظام الرئيسي) بالأسفل للبدء.</b>\n\n"
        f"<b>━━━━━━━━━━━━━━━━━━━━</b>"
    )

    send_temp(message.chat.id, user_id, welcome_text, markup, media_key="welcome")


def check_subscription(user_id):
    channels = config_data.get("channels", [])
    if not channels:
        return True
    for channel in channels:
        try:
            if bot.get_chat_member(channel["id"], user_id).status not in ['member', 'administrator', 'creator']:
                return False
        except:
            return False
    return True


@bot.callback_query_handler(func=lambda call: call.data == "check_sub")
def check_sub(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    if check_subscription(call.from_user.id):
        bot.answer_callback_query(call.id, "تم التحقق بنجاح!", show_alert=True)
        send_admin_notification(call.from_user, "sub", "اشتراك جديد")
        safe_delete(call.message.chat.id, call.message.message_id)
        send_welcome(call.message)
    else:
        bot.answer_callback_query(call.id, "لم تشترك بعد.", show_alert=True)


@bot.callback_query_handler(func=lambda call: call.data == "main_menu")
def main_menu(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    if call.from_user.id in chat_state:
        del chat_state[call.from_user.id]
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("أدوات الإنتاج", callback_data="section_production"),
        InlineKeyboardButton("إدارة القنوات", callback_data="section_channels"),
        InlineKeyboardButton("النظام والتفاصيل", callback_data="section_system"))
    for b_id, b_data in custom_buttons.items():
        markup.add(InlineKeyboardButton(b_data['text'], url=b_data['url']))
    if call.from_user.id == ADMIN_ID:
        markup.add(InlineKeyboardButton("لوحة المطور", callback_data="admin_panel"))
    send_or_edit(call, MENU_TEXTS["main_menu"], markup, media_key="welcome")


@bot.callback_query_handler(func=lambda call: call.data == "section_production")
def section_production(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("إنشاء محتوى", callback_data="menu_create"),
        InlineKeyboardButton("التوليد النصي", callback_data="menu_tools"),
        InlineKeyboardButton("دردشة Gaski", callback_data="start_chat_gaski"),
        InlineKeyboardButton("رجوع", callback_data="main_menu"))
    send_or_edit(call, "<b>أدوات الإنتاج</b>\n\n<b>اختر الأداة:</b>", markup, media_key="welcome")


@bot.callback_query_handler(func=lambda call: call.data == "section_channels")
def section_channels(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("إضافة قناة نشر جديدة", callback_data="user_add_publish_channel"),
        InlineKeyboardButton("إدارة قنواتك المضافة", callback_data="manage_user_channels"),
        InlineKeyboardButton("مغادرة القناة الحالية", callback_data="leave_channel"),
        InlineKeyboardButton("رجوع", callback_data="main_menu"))
    send_or_edit(call, "<b>إدارة القنوات</b>\n\n<b>لتفعيل قناة جديدة تلقائياً، ارفع البوت مشرفاً فيها.</b>", markup, media_key="welcome")


@bot.callback_query_handler(func=lambda call: call.data == "user_add_publish_channel")
def user_add_publish_channel(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    safe_delete(call.message.chat.id, call.message.message_id)
    msg = send_temp(call.message.chat.id, call.from_user.id, "<b>أرسل معرف القناة (مثلاً @MyChannel):</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="section_channels")), track=False)
    if msg:
        bot.register_next_step_handler(msg, save_user_publish_channel, call.from_user.id, msg.message_id)


def save_user_publish_channel(message, uid, waiting_msg_id):
    if not message:
        return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, waiting_msg_id)
    if message.from_user.id != uid or not message.text:
        return
    channel_input = message.text.strip() if message.text.strip().startswith('@') else '@' + message.text.strip()
    for ch in publish_channels:
        if ch['id'].lower() == channel_input.lower():
            return send_temp(message.chat.id, uid, f"<b>⚠️ مضافة مسبقاً:</b> {html.escape(ch['name'])}\n<b>أرسل قناة أخرى.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("حاول مرة أخرى 🔄", callback_data="user_add_publish_channel"), InlineKeyboardButton("رجوع", callback_data="section_channels")))
    try:
        chat = bot.get_chat(channel_input)
        if bot.get_chat_member(channel_input, bot.get_me().id).status not in ['administrator', 'creator']:
            return send_temp(message.chat.id, uid, "<b>❌ البوت ليس مشرفاً.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("حاول مرة أخرى 🔄", callback_data="user_add_publish_channel"), InlineKeyboardButton("رجوع", callback_data="section_channels")))
        publish_channels.append({"id": channel_input, "name": chat.title or channel_input})
        save_json(PUBLISH_CHANNELS_FILE, publish_channels)
        send_temp(message.chat.id, uid, f"<b>✅ تم الإضافة:</b> {html.escape(chat.title or channel_input)}", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_channels")))
    except Exception as e:
        send_temp(message.chat.id, uid, f"<b>❌ خطأ:</b> {html.escape(str(e))}", InlineKeyboardMarkup().add(InlineKeyboardButton("حاول مرة أخرى 🔄", callback_data="user_add_publish_channel"), InlineKeyboardButton("رجوع", callback_data="section_channels")))


@bot.callback_query_handler(func=lambda call: call.data == "manage_user_channels")
def manage_user_channels(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    if not publish_channels:
        return send_or_edit(call, "<b>لا توجد قنوات.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_channels")))
    markup = InlineKeyboardMarkup(row_width=1)
    for i, ch in enumerate(publish_channels):
        markup.add(InlineKeyboardButton(f"❌ حذف {ch['name']}", callback_data=f"remove_pub_ch_{i}"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="section_channels"))
    send_or_edit(call, "<b>قنواتك:</b>", markup, media_key="welcome")


@bot.callback_query_handler(func=lambda call: call.data.startswith("remove_pub_ch_"))
def remove_publish_channel(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    try:
        idx = int(call.data.split("_")[3])
    except:
        return
    if idx < len(publish_channels):
        removed = publish_channels.pop(idx)
        save_json(PUBLISH_CHANNELS_FILE, publish_channels)
        bot.answer_callback_query(call.id, f"تم حذف {removed['name']}.")
    manage_user_channels(call)


@bot.callback_query_handler(func=lambda call: call.data == "section_system")
def section_system(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("لمحة", callback_data="bot_glance"),
        InlineKeyboardButton("الدعوة", callback_data="invite_link"),
        InlineKeyboardButton("السورس", callback_data="show_source"),
        InlineKeyboardButton("رجوع", callback_data="main_menu"))
    send_or_edit(call, "<b>النظام والتفاصيل:</b>", markup, media_key="welcome")


@bot.callback_query_handler(func=lambda call: call.data == "bot_glance")
def bot_glance(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    info = bot.get_me()
    text = f"<b>لمحة</b>\n\n<b>الاسم:</b> {html.escape(info.first_name or '')}\n<b>المعرف:</b> @{info.username}\n<b>الإصدار:</b> <code>v{BOT_VERSION}</code>\n<b>المستخدمين:</b> <code>{len(bot_settings['logged_users'])}</code>\n<b>القنوات:</b> <code>{len(config_data.get('channels', []))}</code>"
    send_or_edit(call, text, InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_system")), media_key="welcome")


@bot.callback_query_handler(func=lambda call: call.data == "invite_link")
def invite_link(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    link = f"https://t.me/{bot.get_me().username}?start=ref_{call.from_user.id}"
    send_or_edit(call, f"<b>رابط الدعوة:</b>\n<code>{link}</code>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_system")), media_key="welcome")


@bot.callback_query_handler(func=lambda call: call.data == "show_source")
def show_source(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    text = f"<b>[ SYSTEM INFO ]</b>\n\n<b>Bot:</b> @{bot.get_me().username}"
    send_or_edit(call, text, InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_system")), media_key="source")


@bot.callback_query_handler(func=lambda call: call.data == "leave_channel")
def leave_channel(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    if str(call.from_user.id) in user_channels:
        del user_channels[str(call.from_user.id)]
        save_json("user_channels.json", user_channels)
    bot.answer_callback_query(call.id, "تم فك الارتباط.")
    section_channels(call)


@bot.callback_query_handler(func=lambda call: call.data == "admin_panel")
def admin_panel(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    if call.from_user.id != ADMIN_ID:
        return
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton("الإحصائيات", callback_data="admin_stats"),
        InlineKeyboardButton("قنوات الاشتراك", callback_data="admin_channels"),
        InlineKeyboardButton("إعدادات البوت", callback_data="admin_bot_settings"),
        InlineKeyboardButton("إعدادات الكلايش", callback_data="admin_templates"),
        InlineKeyboardButton("إعدادات الوسائط", callback_data="admin_media_settings"),
        InlineKeyboardButton("المحظورين", callback_data="admin_banned"),
        InlineKeyboardButton("الأزرار المخصصة", callback_data="admin_custom_buttons"),
        InlineKeyboardButton("الإشعارات", callback_data="admin_notifications"),
        InlineKeyboardButton("الإذاعة", callback_data="admin_broadcast"),
        InlineKeyboardButton("رجوع", callback_data="main_menu"))
    send_or_edit(call, MENU_TEXTS["admin_panel"], markup, media_key="admin")


@bot.callback_query_handler(func=lambda call: call.data == "admin_stats")
def admin_stats(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    text = f"<b>الإحصائيات</b>\n\n<b>المستخدمين:</b> <code>{len(bot_settings['logged_users'])}</code>\n<b>المنشورات:</b> <code>{stats.get('published_count', 0)}</code>\n<b>قنوات الاشتراك:</b> <code>{len(config_data.get('channels', []))}</code>"
    send_or_edit(call, text, InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_panel")))


@bot.callback_query_handler(func=lambda call: call.data == "admin_bot_settings")
def admin_bot_settings(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    status = "مفعل ✅" if bot_settings.get("contact_enabled") else "معطل ❌"
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton("تفعيل", callback_data="toggle_contact_on"),
        InlineKeyboardButton("تعطيل", callback_data="toggle_contact_off"),
        InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, f"<b>الإعدادات</b>\n\n<b>حالة التواصل:</b> {status}", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("toggle_contact_"))
def toggle_contact(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    bot_settings["contact_enabled"] = (call.data == "toggle_contact_on")
    save_json(SETTINGS_FILE, bot_settings)
    admin_bot_settings(call)


@bot.callback_query_handler(func=lambda call: call.data == "admin_notifications")
def admin_notifications(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=2)
    for t in ["login", "ban", "promote", "sub"]:
        markup.add(InlineKeyboardButton(f"تفعيل {t}", callback_data=f"notif_{t}_on"), InlineKeyboardButton(f"تعطيل {t}", callback_data=f"notif_{t}_off"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, "<b>الإشعارات</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("notif_"))
def toggle_notification(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    p = call.data.split("_")
    bot_settings[f"notify_{p[1]}"] = (p[2] == "on")
    save_json(SETTINGS_FILE, bot_settings)
    admin_notifications(call)


@bot.callback_query_handler(func=lambda call: call.data == "admin_media_settings")
def admin_media_settings(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1)
    for k in ["welcome", "create", "tools", "chat", "admin", "force_sub", "source", "ad_media"]:
        markup.add(InlineKeyboardButton(k, callback_data=f"media_set_{k}"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, "<b>الوسائط</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("media_set_"))
def media_set_choice(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    k = call.data.replace("media_set_", "")
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("صورة", callback_data=f"media_upload_{k}_photo"), InlineKeyboardButton("فيديو", callback_data=f"media_upload_{k}_video"), InlineKeyboardButton("رجوع", callback_data="admin_media_settings"))
    send_or_edit(call, f"<b>اختر النوع لـ {k}:</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("media_upload_"))
def media_upload_choice(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    p = call.data.split("_")
    media_save_state[call.from_user.id] = {'key': "_".join(p[2:-1]), 'type': p[-1]}
    send_or_edit(call, "<b>أرسل الوسائط الآن:</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_media_settings")))


@bot.callback_query_handler(func=lambda call: call.data == "admin_templates")
def admin_templates(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1)
    for k in ["welcome", "admin", "source", "force_sub", "ad_media"]:
        markup.add(InlineKeyboardButton(k, callback_data=f"tpl_{k}"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, "<b>الكلايش</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("tpl_") and not call.data.startswith("tpl_del_") and not call.data.startswith("tpl_change_"))
def tpl_action(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    k = call.data.replace("tpl_", "")
    has = config_data["media"].get(k) is not None
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("حذف", callback_data=f"tpl_del_{k}"),
        InlineKeyboardButton("تغيير", callback_data=f"tpl_change_{k}"),
        InlineKeyboardButton("رجوع", callback_data="admin_templates"))
    send_or_edit(call, f"<b>إدارة: {k}</b>\n<b>الحالة:</b> {'موجودة ✅' if has else 'غير موجودة ❌'}", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("tpl_del_"))
def tpl_delete(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    k = call.data.replace("tpl_del_", "")
    config_data["media"][k] = None
    save_config(config_data)
    bot.answer_callback_query(call.id, "تم الحذف.")
    call.data = f"tpl_{k}"
    tpl_action(call)


@bot.callback_query_handler(func=lambda call: call.data.startswith("tpl_change_"))
def tpl_change(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    k = call.data.replace("tpl_change_", "")
    media_save_state[ADMIN_ID] = {'key': k, 'type': 'any'}
    send_or_edit(call, "<b>أرسل الوسائط (يجب أن يحتوي النص على تاك):</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_templates")))


@bot.callback_query_handler(func=lambda call: call.data == "admin_channels")
def admin_channels(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1)
    for i, ch in enumerate(config_data.get("channels", [])):
        markup.add(InlineKeyboardButton(ch['name'], callback_data=f"manage_ch_{i}"))
    markup.add(InlineKeyboardButton("إضافة", callback_data="add_ch"), InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, "<b>قنوات الاشتراك:</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("manage_ch_"))
def manage_channel(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    idx = int(call.data.split("_")[2])
    ch = config_data["channels"][idx]
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("دخول", url=f"https://t.me/{ch['id'].replace('@', '')}"), InlineKeyboardButton("حذف", callback_data=f"del_ch_{idx}"), InlineKeyboardButton("رجوع", callback_data="admin_channels"))
    send_or_edit(call, f"<b>إدارة: {html.escape(ch['name'])}</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("del_ch_"))
def del_ch(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    idx = int(call.data.split("_")[2])
    config_data["channels"].pop(idx)
    save_config(config_data)
    bot.answer_callback_query(call.id, "تم الحذف.")
    admin_channels(call)


@bot.callback_query_handler(func=lambda call: call.data == "add_ch")
def add_ch(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>أرسل معرف القناة:</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_channels")), track=False)
    if msg:
        bot.register_next_step_handler(msg, save_new_channel, msg.message_id)


def save_new_channel(message, msg_id):
    if not message:
        return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, msg_id)
    if message.from_user.id != ADMIN_ID or not message.text:
        return
    c = message.text.strip() if message.text.strip().startswith('@') else '@' + message.text.strip()
    for ch in config_data.get("channels", []):
        if ch['id'].lower() == c.lower():
            return send_temp(message.chat.id, ADMIN_ID, "<b>مضافة مسبقاً.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_channels")))
    try:
        name = bot.get_chat(c).title or c
    except:
        name = c
    config_data["channels"].append({"id": c, "name": name})
    save_config(config_data)
    send_temp(message.chat.id, ADMIN_ID, f"<b>تم الإضافة:</b> {html.escape(name)}", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_channels")))


@bot.callback_query_handler(func=lambda call: call.data == "admin_broadcast")
def admin_broadcast(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>أرسل نص الإذاعة:</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_panel")), track=False)
    if msg:
        bot.register_next_step_handler(msg, do_broadcast, msg.message_id)


def do_broadcast(message, msg_id):
    if not message:
        return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, msg_id)
    if message.from_user.id != ADMIN_ID or not message.text:
        return
    s, f = 0, 0
    msg = send_temp(message.chat.id, ADMIN_ID, "<b>جاري الإذاعة...</b>", track=False)
    for uid in list(user_settings.keys()):
        try:
            bot.send_message(uid, f"<b>إعلان من المطور:</b>\n\n{html.escape(message.text)}", parse_mode='HTML')
            s += 1
            time.sleep(0.05)
        except:
            f += 1
    if msg:
        bot.edit_message_text(f"<b>تم الإرسال: {s} | فشل: {f}</b>", chat_id=message.chat.id, message_id=msg.message_id, reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_panel")))


@bot.callback_query_handler(func=lambda call: call.data == "admin_banned")
def admin_banned(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1).add(InlineKeyboardButton("حظر", callback_data="ban_user"), InlineKeyboardButton("إلغاء الحظر", callback_data="unban_user"), InlineKeyboardButton("عرض المحظورين", callback_data="show_banned"), InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, "<b>المحظورين</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data == "ban_user")
def ban_user(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>أرسل الآيدي أو المعرف:</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_banned")), track=False)
    if msg:
        bot.register_next_step_handler(msg, process_ban_user, msg.message_id)


def process_ban_user(message, msg_id):
    if not message:
        return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, msg_id)
    if message.from_user.id != ADMIN_ID or not message.text:
        return
    t = message.text.strip()
    try:
        if t.startswith('@'):
            c = bot.get_chat(t)
            uid, n, u = str(c.id), c.first_name or "User", t
        else:
            uid, n, u = t, "User", "None"
        banned_users[uid] = {"name": n, "username": u}
        save_json(BANNED_FILE, banned_users)
        send_temp(message.chat.id, ADMIN_ID, f"<b>تم الحظر:</b> {html.escape(n)}", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))
    except Exception as e:
        send_temp(message.chat.id, ADMIN_ID, f"<b>خطأ:</b> {html.escape(str(e))}", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))


@bot.callback_query_handler(func=lambda call: call.data == "unban_user")
def unban_user(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>أرسل الآيدي لإلغاء الحظر:</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_banned")), track=False)
    if msg:
        bot.register_next_step_handler(msg, process_unban_user, msg.message_id)


def process_unban_user(message, msg_id):
    if not message:
        return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, msg_id)
    if message.from_user.id != ADMIN_ID or not message.text:
        return
    uid = message.text.strip()
    if uid in banned_users:
        del banned_users[uid]
        save_json(BANNED_FILE, banned_users)
        send_temp(message.chat.id, ADMIN_ID, f"<b>تم إلغاء الحظر:</b> {uid}", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))
    else:
        send_temp(message.chat.id, ADMIN_ID, "<b>غير موجود.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))


@bot.callback_query_handler(func=lambda call: call.data == "show_banned")
def show_banned(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    t = "<b>المحظورين:</b>\n" + "".join([f"- {html.escape(str(v.get('name', '')))} (<code>{k}</code>)\n" for k, v in banned_users.items()]) if banned_users else "<b>لا يوجد.</b>"
    send_or_edit(call, t, InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))


@bot.callback_query_handler(func=lambda call: call.data == "admin_custom_buttons")
def admin_custom_buttons(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1).add(InlineKeyboardButton("إنشاء", callback_data="create_custom_btn"), InlineKeyboardButton("حذف", callback_data="delete_custom_btn"), InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, "<b>الأزرار المخصصة</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data == "create_custom_btn")
def create_custom_btn(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    button_builder_state[ADMIN_ID] = {}
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>أرسل اسم الزر:</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_custom_buttons")), track=False)
    if msg:
        bot.register_next_step_handler(msg, process_btn_name, msg.message_id)


def process_btn_name(message, msg_id):
    if not message:
        return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, msg_id)
    if message.from_user.id != ADMIN_ID or not message.text:
        return
    button_builder_state[ADMIN_ID]['name'] = message.text.strip()
    msg = send_temp(message.chat.id, ADMIN_ID, "<b>أرسل الرابط:</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_custom_buttons")), track=False)
    if msg:
        bot.register_next_step_handler(msg, process_btn_url, msg.message_id)


def process_btn_url(message, msg_id):
    if not message:
        return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, msg_id)
    if message.from_user.id != ADMIN_ID or not message.text:
        return
    u = message.text.strip()
    if not u.startswith(("http", "tg://")):
        return send_temp(message.chat.id, ADMIN_ID, "<b>رابط خاطئ.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_custom_buttons")))
    b_id = str(int(time.time()))
    custom_buttons[b_id] = {"text": button_builder_state[ADMIN_ID]['name'], "url": u}
    save_json(CUSTOM_BTNS_FILE, custom_buttons)
    send_temp(message.chat.id, ADMIN_ID, "<b>تم الإنشاء ✅</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_custom_buttons")))


@bot.callback_query_handler(func=lambda call: call.data == "delete_custom_btn")
def delete_custom_btn(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    if not custom_buttons:
        return send_or_edit(call, "<b>لا يوجد.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_custom_buttons")))
    markup = InlineKeyboardMarkup(row_width=1)
    for b_id, b_data in custom_buttons.items():
        markup.add(InlineKeyboardButton(b_data['text'], callback_data=f"confirm_del_btn_{b_id}"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="admin_custom_buttons"))
    send_or_edit(call, "<b>اختر للحذف:</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("confirm_del_btn_"))
def confirm_delete_btn(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    b_id = call.data.replace("confirm_del_btn_", "")
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("نعم", callback_data=f"execute_del_btn_{b_id}"), InlineKeyboardButton("إلغاء", callback_data="admin_custom_buttons"))
    send_or_edit(call, "<b>تأكيد الحذف؟</b>", markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("execute_del_btn_"))
def execute_delete_btn(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    b_id = call.data.replace("execute_del_btn_", "")
    if b_id in custom_buttons:
        del custom_buttons[b_id]
        save_json(CUSTOM_BTNS_FILE, custom_buttons)
    admin_custom_buttons(call)


@bot.callback_query_handler(func=lambda call: call.data == "menu_create")
def menu_create(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=2).add(InlineKeyboardButton("صورة", callback_data="send_photo_mode"), InlineKeyboardButton("فيديو", callback_data="send_video_mode"), InlineKeyboardButton("متحركة", callback_data="send_animation_mode"), InlineKeyboardButton("رجوع", callback_data="section_production"))
    send_or_edit(call, MENU_TEXTS["menu_create"], markup, media_key="create")


@bot.callback_query_handler(func=lambda call: call.data == "send_photo_mode")
def trigger_photo_mode(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    image_gen_state[call.from_user.id] = {'step': 'waiting_for_photo'}
    send_or_edit(call, MENU_TEXTS["waiting_for_photo"], InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="menu_create")), media_key="create")


@bot.callback_query_handler(func=lambda call: call.data == "send_video_mode")
def trigger_video_mode(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    video_gen_state[call.from_user.id] = {'step': 'waiting_for_video'}
    send_or_edit(call, MENU_TEXTS["waiting_for_video"], InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="menu_create")), media_key="create")


@bot.callback_query_handler(func=lambda call: call.data == "send_animation_mode")
def trigger_animation_mode(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    video_gen_state[call.from_user.id] = {'step': 'waiting_for_animation'}
    send_or_edit(call, MENU_TEXTS["waiting_for_animation"], InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="menu_create")), media_key="create")


@bot.callback_query_handler(func=lambda call: call.data == "menu_tools")
def menu_tools(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    markup = InlineKeyboardMarkup(row_width=1).add(InlineKeyboardButton("إعلان", callback_data="start_ad_builder"), InlineKeyboardButton("حقوق", callback_data="start_audio_edit"), InlineKeyboardButton("رجوع", callback_data="section_production"))
    send_or_edit(call, MENU_TEXTS["menu_tools"], markup, media_key="tools")


@bot.callback_query_handler(func=lambda call: call.data == "start_chat_gaski")
def start_gaski_chat(call):
    try:
        bot.answer_callback_query(call.id)
    except:
        pass
    chat_state[call.from_user.id] = True
    send_or_edit(call, MENU_TEXTS["start_chat_gaski"], InlineKeyboardMarkup().add(InlineKeyboardButton("إنهاء", callback_data="section_production")), media_key="chat")


@bot.message_handler(func=lambda m: m.from_user.id in chat_state, content_types=['text', 'photo'])
def handle_chat_message(message):
    if message.text and message.text.startswith('/'):
        return
    uid = message.from_user.id
    if not bot_settings.get("contact_enabled", True):
        return send_temp(message.chat.id, uid, "<b>التواصل معطل.</b>")
    safe_delete(message.chat.id, message.message_id)
    clear_temp(message.chat.id, uid)
    msg = send_temp(message.chat.id, uid, "<b>يفكر...</b>", track=False)
    try:
        content = []
        if message.photo:
            file_info = bot.get_file(message.photo[-1].file_id)
            downloaded = bot.download_file(file_info.file_path)
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(downloaded).decode('utf-8')}"}})
            u_text = message.caption if message.caption else "ماذا في الصورة؟"
        else:
            u_text = message.text or ""
        content.append({"type": "text", "text": u_text})
        res = client.chat.completions.create(messages=[{"role": "system", "content": "أنت مساعد ذكي. استخدم (**النص**) للخط العريض. اكتب بالعربية."}, {"role": "user", "content": content}], model=GROQ_MODEL, max_tokens=500)
        if msg:
            safe_delete(message.chat.id, msg.message_id)
        sent = bot.send_message(message.chat.id, format_ai_response(res.choices[0].message.content), reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("إنهاء", callback_data="section_production")), parse_mode='HTML')
        track_temp(uid, sent.message_id)
    except Exception as e:
        if msg:
            safe_delete(message.chat.id, msg.message_id)
        bot.send_message(message.chat.id, f"<b>خطأ:</b> {html.escape(str(e))}", parse_mode='HTML')


@bot.message_handler(content_types=['photo', 'video', 'video_note', 'animation'])
def handle_media(message):
    uid = message.from_user.id
    if uid in chat_state:
        return
    if uid == ADMIN_ID and uid in media_save_state:
        state = media_save_state[uid]
        key, mtype = state['key'], state['type']
        file_id = None
        if mtype == "photo" and message.photo:
            file_id = message.photo[-1].file_id
        elif mtype == "video":
            file_id = message.video.file_id if message.video else (message.video_note.file_id if message.video_note else (message.animation.file_id if message.animation else None))
        if not file_id and mtype == "any":
            file_id = message.photo[-1].file_id if message.photo else (message.video.file_id if message.video else (message.video_note.file_id if message.video_note else (message.animation.file_id if message.animation else None)))
        if not file_id:
            return send_temp(message.chat.id, uid, "<b>نوع خاطئ.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_media_settings")))
        if mtype == "any":
            t_c = message.caption if message.caption else message.text
            if not t_c or "tg://user?id=" not in t_c:
                return send_temp(message.chat.id, uid, "<b>يجب وضع تاك.</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_templates")))
        config_data["media"][key] = file_id
        save_config(config_data)
        del media_save_state[uid]
        safe_delete(message.chat.id, message.message_id)
        send_temp(message.chat.id, uid, "<b>تم الحفظ ✅</b>", InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_media_settings")))


@bot.callback_query_handler(func=lambda call: True)
def fallback_callback(call):
    print(f"⚠️ [UNHANDLED] data='{call.data}'")
    try:
        bot.answer_callback_query(call.id, "هذا الزر غير مفعل.", show_alert=False)
    except:
        pass


if __name__ == "__main__":
    print(f"Red World Bot v{BOT_VERSION} is running...")
    try:
        bot.remove_webhook()
        print("Webhook removed.")
    except Exception as e:
        print(f"remove_webhook warning: {e}")
    print("Starting infinity polling...")
    bot.infinity_polling(timeout=60, long_polling_timeout=60)
