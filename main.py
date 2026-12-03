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
GROQ_MODEL = "llama-3.3-70b-versatile"   # ✅ موديل صحيح ومتاح في Groq
BOT_VERSION = "2.2.0"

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
banned_users = {}
custom_buttons = {}
button_builder_state = {}
content_step_state = {}

default_bot_settings = {
    "contact_enabled": True, "notify_login": True, "notify_ban": True,
    "notify_promote": True, "notify_sub": True,
    "stats": {"total_logins": 0, "total_bans": 0, "total_promotes": 0, "total_subs": 0},
    "logged_users": []
}

# ==========================================
# 2. إدارة الإعدادات والحفظ
# ==========================================
def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"channels": [], "media": {"welcome": None, "create": None, "tools": None,
            "chat": None, "admin": None, "force_sub": None, "source": None, "ad_media": None}}

def save_config(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

config_data = load_config()
if "media" not in config_data: config_data["media"] = {}
for k in ["welcome", "create", "tools", "chat", "admin", "force_sub", "source", "ad_media"]:
    if k not in config_data["media"]: config_data["media"][k] = None

def load_json(file, default=None):
    if os.path.exists(file):
        with open(file, "r", encoding="utf-8") as f: return json.load(f)
    return default if default is not None else {}

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=4)

user_channels = load_json("user_channels.json")
stats = load_json("stats.json")
rights_config = load_json(RIGHTS_CONFIG_FILE)
banned_users = load_json(BANNED_FILE)
custom_buttons = load_json(CUSTOM_BTNS_FILE)
publish_channels = load_json(PUBLISH_CHANNELS_FILE, [])

bot_settings = load_json(SETTINGS_FILE, default_bot_settings.copy())
if "logged_users" not in bot_settings: bot_settings["logged_users"] = []
if "published_count" not in stats: stats["published_count"] = 0

# ==========================================
# 3. الكليشات (النصوص)
# ==========================================
MENU_TEXTS = {
    "main_menu": "<b>لوحة التحكم الرئيسية</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>مرحباً بك في مركز التحكم.</b>\n<b>اختر القسم المناسب من الأزرار أدناه.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "menu_create": "<b>استوديو المحتوى</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ إرسال صورة:</b> <b>لتصميم صورة مع عبارة.</b>\n<b>↺ إرسال فيديو:</b> <b>لتصميم فيديو مع عبارة.</b>\n<b>↺ إرسال متحركة:</b> <b>لتصميم GIF مع عبارة.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "menu_tools": "<b>أدوات النشر</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ إعلان ترويجي:</b> <b>لبناء إعلان.</b>\n<b>↺ حقوق النشر:</b> <b>لإضافة غلاف صوتي.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "start_chat_gaski": "<b>دردشة Gaski</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ أهلاً بك في العقل المدبر.</b>\n<b>↺ تحدث معي بحرية.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "start_ad_builder": "<b>بروتوكول الإعلان</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الخطوة 1/4: أرسل الكليشة (نص الإعلان) الآن.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "ad_media_type": "<b>اختيار نوع الوسائط</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الأنواع المتاحة:</b>\n<b>• صورة:</b> <b>إعلان بصورة + نص + أزرار.</b>\n<b>• فيديو:</b> <b>إعلان بفيديو + نص + أزرار.</b>\n<b>• تخطي الوسائط:</b> <b>إعلان نصي فقط بدون وسائط.</b>\n\n<b>↺ اختر النوع المناسب لإعلانك.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "start_audio_edit": "<b>ختم الحقوق</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ أرسل صورة الغلاف أولاً.</b>\n<b>↺ ثم أرسل ملف الصوت MP3.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "send_photo_mode": "<b>أرسل الصورة الآن:</b>\n\n<b>↺ سيتم تصميمها وإضافة العبارة.</b>",
    "send_video_mode": "<b>أرسل الفيديو الآن:</b>\n\n<b>↺ سيتم تصميمه وإضافة العبارة.</b>",
    "send_animation_mode": "<b>أرسل المتحركة (GIF) الآن:</b>\n\n<b>↺ سيتم تصميمها وإضافة العبارة.</b>",
    "waiting_for_photo": "<b>في انتظار الصورة:</b>\n\n<b>↺ يرجى إرسال الصورة الآن.</b>",
    "waiting_for_video": "<b>في انتظار الفيديو:</b>\n\n<b>↺ يرجى إرسال الفيديو الآن.</b>",
    "waiting_for_animation": "<b>في انتظار المتحركة:</b>\n\n<b>↺ يرجى إرسال الصورة المتحركة (GIF) الآن.</b>",
    "welcome": "<b>بوابة عالم الأحمر</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>مرحباً بك في R W | Bot</b>\n\n<b>↺ تصميم المحتوى:</b> <b>صور وفيديوهات.</b>\n<b>↺ التوليد النصي:</b> <b>إعلانات وحقوق.</b>\n<b>↺ حماية القنوات:</b> <b>اشتراك إجباري.</b>\n<b>↺ دردشة مباشرة:</b> <b>مع الذكاء الاصطناعي.</b>\n\n<b>↺ اضغط على الزر أدناه للبدء.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>",
    "admin_panel": "<b>لوحة المطور</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الإحصائيات:</b> <b>أرقام البوت.</b>\n<b>↺ قنوات الاشتراك:</b> <b>إدارة القنوات.</b>\n<b>↺ الإعدادات:</b> <b>البوت والإشعارات.</b>\n<b>↺ الإذاعة:</b> <b>رسالة للجميع.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>"
}

# ==========================================
# 4. دوال مساعدة
# ==========================================
def convert_to_jpg(image_bytes):
    try:
        img = Image.open(io.BytesIO(image_bytes))
        if img.mode in ("RGBA", "P"): img = img.convert("RGB")
        img.thumbnail((200, 200))
        output = io.BytesIO()
        img.save(output, format="JPEG", quality=75)
        return output.getvalue()
    except: return image_bytes

def apply_blur_to_image(image_bytes, radius=15):
    try:
        img = Image.open(io.BytesIO(image_bytes))
        blurred_img = img.filter(ImageFilter.GaussianBlur(radius))
        output = io.BytesIO()
        if blurred_img.mode in ("RGBA", "P"): blurred_img = blurred_img.convert("RGB")
        blurred_img.save(output, format="JPEG", quality=90)
        return output.getvalue()
    except: return image_bytes

def rebuild_audio_with_cover(original_audio_bytes, cover_bytes, title="Red World", artist="@Eror_7"):
    try:
        audio_buffer = io.BytesIO(original_audio_bytes)
        audio = MP3(audio_buffer, ID3=ID3)
        try: audio.delete()
        except ID3Error: pass
        audio.add_tags()
        audio.tags.add(TIT2(encoding=3, text=title))
        audio.tags.add(TPE1(encoding=3, text=artist))
        cover_data_jpg = convert_to_jpg(cover_bytes) if cover_bytes else b''
        if cover_data_jpg:
            audio.tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=cover_data_jpg))
        audio.save(audio_buffer)
        audio_buffer.seek(0)
        return audio_buffer.getvalue(), cover_data_jpg
    except: return original_audio_bytes, cover_bytes

def check_subscription(user_id):
    channels = config_data.get("channels", [])
    if not channels: return True
    for channel in channels:
        try:
            member = bot.get_chat_member(channel["id"], user_id)
            if member.status not in ['member', 'administrator', 'creator']: return False
        except: return False
    return True

def safe_delete(chat_id, message_id):
    try: bot.delete_message(chat_id, message_id)
    except: pass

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
        except Exception as e:
            print(f"[send_temp photo fail] {e}")
            try:
                sent = bot.send_video(chat_id, file_id, caption=text, reply_markup=markup, parse_mode='HTML')
            except Exception as e2:
                print(f"[send_temp video fail] {e2}")
    if not sent:
        try:
            sent = bot.send_message(chat_id, text, reply_markup=markup, parse_mode='HTML')
        except Exception as e:
            print(f"[send_temp message fail] {e}")
            try:
                plain = re.sub(r'<[^>]+>', '', text)
                sent = bot.send_message(chat_id, plain, reply_markup=markup)
            except Exception as e3:
                print(f"[send_temp plain fail] {e3}")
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
                bot.edit_message_caption(chat_id=chat_id, message_id=mid,
                                          caption=text, reply_markup=markup, parse_mode='HTML')
                return call.message
            except Exception:
                pass 
        bot.edit_message_text(chat_id=chat_id, message_id=mid,
                              text=text, reply_markup=markup, parse_mode='HTML')
        return call.message
    except Exception as e:
        print(f"[send_or_edit edit fail] {e}")

    safe_delete(chat_id, mid)
    clear_temp(chat_id, uid)
    return send_temp(chat_id, uid, text, markup, media_key)

def format_ai_response(text):
    if not text: return ""
    text = html.escape(text)                                # ✅ حماية HTML
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)
    text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
    return text

def send_admin_notification(user, action_type, custom_text):
    try:
        if getattr(user, 'is_bot', False): return
        if not bot_settings.get(f"notify_{action_type}", True): return
        stat_key_map = {
            "login": "total_logins", "ban": "total_bans",
            "promote": "total_promotes", "sub": "total_subs",
            "publish_channel": "total_publish_channels"
        }
        stat_key = stat_key_map.get(action_type, f"total_{action_type}s")
        bot_settings["stats"][stat_key] = bot_settings["stats"].get(stat_key, 0) + 1
        save_json(SETTINGS_FILE, bot_settings)
        count = bot_settings["stats"].get(stat_key, 0)
        mention = get_mention(user)
        markup = InlineKeyboardMarkup().add(InlineKeyboardButton(user.first_name or "User", url=f"tg://user?id={user.id}"))
        text = (f"<b>{custom_text}</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
                f"<b>↺ الاسم:</b> {mention}\n"
                f"<b>↺ المعرف:</b> @{user.username if user.username else 'لا يوجد'}\n"
                f"<b>↺ الآيدي:</b> <code>{user.id}</code>\n"
                f"<b>↺ العدد الإجمالي:</b> <code>{count}</code>")
        bot.send_message(ADMIN_ID, text, reply_markup=markup, parse_mode='HTML')
    except Exception as e:
        print(f"[admin_notify fail] {e}")
        # ==========================================
# 4.5 🛡️ نظام التحقق التلقائي
# ==========================================
@bot.my_chat_member_handler()
def auto_verify_channel(message: ChatMemberUpdated):
    try:
        if message.new_chat_member.status != 'administrator':
            return
        chat_id = message.chat.id
        user_id = message.from_user.id
        chat_title = message.chat.title or "قناة بدون اسم"

        user_channels[str(user_id)] = str(chat_id)
        save_json("user_channels.json", user_channels)

        text = (f"<b>تم التحقق التلقائي بنجاح ✅</b>\n"
                f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
                f"<b>↺ القناة:</b> {html.escape(chat_title)}\n"
                f"<b>↺ الآيدي:</b> <code>{chat_id}</code>\n\n"
                f"<b>↺ تم ربط القناة بحسابك تلقائياً، ويمكنك الآن العودة للبوت لإدارتها.</b>")
        markup = InlineKeyboardMarkup().add(InlineKeyboardButton("العودة للقائمة الرئيسية", callback_data="main_menu"))
        bot.send_message(user_id, text, reply_markup=markup, parse_mode='HTML')
        send_admin_notification(message.from_user, "promote", "تم رفع البوت مشرفاً في قناة جديدة (تلقائي)")
    except Exception as e:
        print(f"[auto_verify_channel fail] {e}")

# ==========================================
# 5. أوامر البداية
# ==========================================
@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    safe_delete(message.chat.id, message.message_id)
    clear_temp(message.chat.id, user_id)

    if str(user_id) in banned_users:
        return send_temp(message.chat.id, user_id, "<b>عذراً، أنت محظور من استخدام البوت.</b>")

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
        return send_temp(message.chat.id, user_id,
                         f"<b>بوابة مغلقة</b>\n\n<b>عذراً {mention}، يجب عليك الاشتراك في القنوات التالية أولاً لتتمكن من استخدام البوت.</b>",
                         markup, media_key="force_sub")

    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("المبرمج", url=f"tg://user?id={ADMIN_ID}"))

    welcome_text = MENU_TEXTS["welcome"].replace("مرحباً بك", f"مرحباً بك {mention}")
    send_temp(message.chat.id, user_id, welcome_text, markup, media_key="welcome")

@bot.callback_query_handler(func=lambda call: call.data == "check_sub")
def check_sub(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if check_subscription(call.from_user.id):
        bot.answer_callback_query(call.id, "تم التحقق بنجاح!", show_alert=True)
        send_admin_notification(call.from_user, "sub", "اشتراك جديد تم التحقق منه")
        safe_delete(call.message.chat.id, call.message.message_id)
        send_welcome(call.message)
    else:
        bot.answer_callback_query(call.id, "لم تشترك في جميع القنوات بعد.", show_alert=True)

# ==========================================
# 6. لوحة التحكم الرئيسية
# ==========================================
def get_main_panel(user_id):
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(
        InlineKeyboardButton("أدوات الإنتاج", callback_data="section_production"),
        InlineKeyboardButton("إدارة القنوات", callback_data="section_channels"),
        InlineKeyboardButton("النظام والتفاصيل", callback_data="section_system")
    )
    for btn_id, btn_data in custom_buttons.items():
        markup.add(InlineKeyboardButton(btn_data['text'], url=btn_data['url']))
    if user_id == ADMIN_ID:
        markup.add(InlineKeyboardButton("لوحة المطور", callback_data="admin_panel"))
    return markup

@bot.callback_query_handler(func=lambda call: call.data == "main_menu")
def main_menu(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    uid = call.from_user.id
    if uid in chat_state: del chat_state[uid]
    markup = get_main_panel(uid)
    send_or_edit(call, MENU_TEXTS["main_menu"], markup, media_key="welcome")

@bot.callback_query_handler(func=lambda call: call.data == "section_production")
def section_production(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("إنشاء محتوى (صورة/فيديو/متحركة)", callback_data="menu_create"),
        InlineKeyboardButton("التوليد النصي والإعلانات", callback_data="menu_tools"),
        InlineKeyboardButton("دردشة Gaski", callback_data="start_chat_gaski"),
        InlineKeyboardButton("رجوع", callback_data="main_menu")
    )
    text = "<b>أدوات الإنتاج</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر الأداة التي تريد استخدامها:</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>"
    send_or_edit(call, text, markup, media_key="welcome")

@bot.callback_query_handler(func=lambda call: call.data == "section_channels")
def section_channels(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    
    # تم إزالة زر "أضف البوت لقناتك" بناءً على طلبك
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("إضافة قناة نشر جديدة", callback_data="user_add_publish_channel"),
        InlineKeyboardButton("إدارة قنواتك المضافة", callback_data="manage_user_channels"),
        InlineKeyboardButton("مغادرة القناة الحالية", callback_data="leave_channel"),
        InlineKeyboardButton("رجوع", callback_data="main_menu")
    )
    text = "<b>إدارة القنوات</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر الإجراء المطلوب:</b>\n\n<b>ملاحظة:</b> لتفعيل قناة جديدة تلقائياً، فقط قم برفع البوت مشرفاً فيها وسيتم تفعيلها فوراً.\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>"
    send_or_edit(call, text, markup, media_key="welcome")

@bot.callback_query_handler(func=lambda call: call.data == "section_system")
def section_system(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("لمحة عن البوت", callback_data="bot_glance"),
        InlineKeyboardButton("رابط دعوة البوت", callback_data="invite_link"),
        InlineKeyboardButton("السورس", callback_data="show_source"),
        InlineKeyboardButton("رجوع", callback_data="main_menu")
    )
    text = "<b>النظام والتفاصيل</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>معلومات إضافية عن البوت والنظام:</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>"
    send_or_edit(call, text, markup, media_key="welcome")

@bot.callback_query_handler(func=lambda call: call.data == "user_add_publish_channel")
def user_add_publish_channel(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    uid = call.from_user.id
    
    text = "<b>إضافة قناة نشر جديدة</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>أرسل معرف القناة الآن (مثلاً: @MyChannel).</b>\n\n<b>ملاحظة: يجب أن يكون البوت مشرفاً في القناة.</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="section_channels"))
    
    safe_delete(call.message.chat.id, call.message.message_id)
    msg = send_temp(call.message.chat.id, uid, text, markup, track=False)
    
    if msg:
        bot.register_next_step_handler(msg, save_user_publish_channel, uid, msg.message_id)

def save_user_publish_channel(message, uid, waiting_msg_id):
    if not message: return
    safe_delete(message.chat.id, message.message_id)
    safe_delete(message.chat.id, waiting_msg_id)
    
    if message.from_user.id != uid: return
    if not message.text or message.text == "إلغاء": return
    
    channel_input = message.text.strip()
    if not channel_input.startswith('@'): channel_input = '@' + channel_input

    # فلترة التكرار
    for ch in publish_channels:
        if ch['id'].lower() == channel_input.lower():
            markup = InlineKeyboardMarkup(row_width=1).add(
                InlineKeyboardButton("حاول مرة أخرى 🔄", callback_data="user_add_publish_channel"),
                InlineKeyboardButton("رجوع للقائمة", callback_data="section_channels")
            )
            return send_temp(message.chat.id, uid, 
                             f"<b>⚠️ هذه القناة مضافة مسبقاً:</b>\n{html.escape(ch['name'])}\n\n<b>لا يمكنك إضافتها مرتين، يرجى إرسال قناة أخرى.</b>",
                             markup)

    # التحقق من صلاحيات البوت
    try:
        chat = bot.get_chat(channel_input)
        channel_name = chat.title or channel_input
        
        bot_member = bot.get_chat_member(channel_input, bot.get_me().id)
        if bot_member.status not in ['administrator', 'creator']:
            markup = InlineKeyboardMarkup(row_width=1).add(
                InlineKeyboardButton("حاول مرة أخرى 🔄", callback_data="user_add_publish_channel"),
                InlineKeyboardButton("رجوع للقائمة", callback_data="section_channels")
            )
            return send_temp(message.chat.id, uid,
                             "<b>❌ خطأ: البوت ليس مشرفاً في هذه القناة.</b>\n\nيرجى رفع البوت مشرفاً أولاً.",
                             markup)
                             
    except Exception as e:
        markup = InlineKeyboardMarkup(row_width=1).add(
            InlineKeyboardButton("حاول مرة أخرى 🔄", callback_data="user_add_publish_channel"),
            InlineKeyboardButton("رجوع للقائمة", callback_data="section_channels")
        )
        return send_temp(message.chat.id, uid,
                         f"<b>❌ خطأ في الوصول للقناة:</b>\n{html.escape(str(e))}\n\nيرجى التأكد من المعرف أو رفع البوت مشرفاً.",
                         markup)

    # حفظ القناة بنجاح
    publish_channels.append({"id": channel_input, "name": channel_name})
    save_json(PUBLISH_CHANNELS_FILE, publish_channels)
    
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("إضافة قناة أخرى", callback_data="user_add_publish_channel"),
        InlineKeyboardButton("رجوع للقائمة", callback_data="section_channels")
    )
    send_temp(message.chat.id, uid,
              f"<b>✅ تم إضافة قناة النشر بنجاح:</b>\n{html.escape(channel_name)}\n\n<b>الآن يمكنك اختيارها عند النشر.</b>",
              markup)

@bot.callback_query_handler(func=lambda call: call.data == "manage_user_channels")
def manage_user_channels(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    uid = call.from_user.id
    
    if not publish_channels:
        markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_channels"))
        return send_or_edit(call, "<b>لا توجد قنوات مضافة حالياً.</b>", markup)

    markup = InlineKeyboardMarkup(row_width=1)
    for i, ch in enumerate(publish_channels):
        markup.add(InlineKeyboardButton(f"❌ حذف {ch['name']}", callback_data=f"remove_pub_ch_{i}"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="section_channels"))
    
    text = "<b>قنواتك المضافة حالياً:</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اضغط على القناة لحذفها من القائمة:</b>"
    send_or_edit(call, text, markup, media_key="welcome")

@bot.callback_query_handler(func=lambda call: call.data.startswith("remove_pub_ch_"))
def remove_publish_channel(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    try:
        idx = int(call.data.split("_")[3])
    except:
        return
        
    if idx < len(publish_channels):
        removed = publish_channels.pop(idx)
        save_json(PUBLISH_CHANNELS_FILE, publish_channels)
        bot.answer_callback_query(call.id, f"تم حذف {removed['name']} بنجاح.")
    manage_user_channels(call)
    @bot.callback_query_handler(func=lambda call: call.data == "bot_glance")
def bot_glance(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    bot_info = bot.get_me()
    total_users = len(user_settings)
    posts = stats.get("published_count", 0)
    channels_count = len(config_data.get("channels", []))
    text = (f"<b>لمحة عن البوت</b>\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
            f"<b>الاسم:</b> {html.escape(bot_info.first_name or '')}\n"
            f"<b>المعرف:</b> @{bot_info.username}\n"
            f"<b>الإصدار:</b> <code>v{BOT_VERSION}</code>\n\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
            f"<b>ماذا يفعل هذا البوت؟</b>\n\n"
            f"<b>• تصميم المحتوى:</b> <b>إضافة عبارات على الصور والفيديوهات.</b>\n"
            f"<b>• التوليد النصي:</b> <b>إنشاء إعلانات وحقوق بالذكاء الاصطناعي.</b>\n"
            f"<b>• حقوق النشر:</b> <b>إضافة غلاف وبيانات لملفات الصوت.</b>\n"
            f"<b>• إدارة القنوات:</b> <b>ربط القنوات والنشر التلقائي فيها.</b>\n"
            f"<b>• الحماية:</b> <b>نظام اشتراك إجباري ومنع الحفظ.</b>\n"
            f"<b>• الدردشة:</b> <b>التحدث مع الذكاء الاصطناعي مباشرة.</b>\n\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
            f"<b>المستخدمين:</b> <code>{total_users}</code>\n"
            f"<b>المنشورات:</b> <code>{posts}</code>\n"
            f"<b>القنوات المربوطة:</b> <code>{channels_count}</code>\n\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
            f"<b>المطور:</b> <a href='tg://user?id={ADMIN_ID}'>اضغط هنا للتواصل</a>")
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_system"))
    send_or_edit(call, text, markup, media_key="welcome")

@bot.callback_query_handler(func=lambda call: call.data == "invite_link")
def invite_link(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    bot_username = bot.get_me().username
    link = f"https://t.me/{bot_username}?start=ref_{call.from_user.id}"
    text = (f"<b>رابط الدعوة الخاص بك</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
            f"<b>شارك هذا الرابط لدعوة أصدقائك:</b>\n<code>{link}</code>\n\n"
            f"<b>يمكنك نسخ الرابط بالضغط عليه.</b>\n\n<b>━━━━━━━━━━━━━━━━━━━━</b>")
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_system"))
    send_or_edit(call, text, markup, media_key="welcome")

# ==========================================
# 7. لوحة المطور
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data == "admin_panel")
def admin_panel(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID:
        return bot.answer_callback_query(call.id, "للمطور فقط!", show_alert=True)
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
        InlineKeyboardButton("رجوع", callback_data="main_menu")
    )
    send_or_edit(call, MENU_TEXTS["admin_panel"], markup, media_key="admin")

@bot.callback_query_handler(func=lambda call: call.data == "admin_stats")
def admin_stats(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    total_users = len(user_settings)
    posts = stats.get("published_count", 0)
    channels_count = len(config_data.get("channels", []))
    text = (f"<b>إحصائيات البوت</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
            f"<b>- إجمالي المستخدمين:</b> <code>{total_users}</code>\n"
            f"<b>- المنشورات:</b> <code>{posts}</code>\n"
            f"<b>- قنوات الاشتراك:</b> <code>{channels_count}</code>")
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_bot_settings")
def admin_bot_settings(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    status = "مفعل ✅" if bot_settings.get("contact_enabled") else "معطل ❌"
    text = f"<b>إعدادات البوت</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ حالة التواصل:</b> {status}\n\n<b>اختر الإجراء المطلوب:</b>"
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton("تفعيل التواصل", callback_data="toggle_contact_on"),
        InlineKeyboardButton("تعطيل التواصل", callback_data="toggle_contact_off"),
        InlineKeyboardButton("تحديث البوت", callback_data="refresh_bot"),
        InlineKeyboardButton("رجوع", callback_data="admin_panel")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("toggle_contact_"))
def toggle_contact(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    state = True if call.data == "toggle_contact_on" else False
    bot_settings["contact_enabled"] = state
    save_json(SETTINGS_FILE, bot_settings)
    bot.answer_callback_query(call.id, "تم التحديث.")
    admin_bot_settings(call)

@bot.callback_query_handler(func=lambda call: call.data == "refresh_bot")
def refresh_bot(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    bot.answer_callback_query(call.id, "جاري التحديث...")
    send_or_edit(call, "<b>تم تحديث البوت وإعادة تشغيله بنجاح ✅</b>",
                 InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_panel")))

@bot.callback_query_handler(func=lambda call: call.data == "admin_notifications")
def admin_notifications(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>إعدادات الإشعارات</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>تحكم في الإشعارات التي تصلك:</b>"
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(InlineKeyboardButton("تفعيل اشعار الدخول", callback_data="notif_login_on"),
               InlineKeyboardButton("تعطيل اشعار الدخول", callback_data="notif_login_off"))
    markup.add(InlineKeyboardButton("تفعيل اشعار الحظر", callback_data="notif_ban_on"),
               InlineKeyboardButton("تعطيل اشعار الحظر", callback_data="notif_ban_off"))
    markup.add(InlineKeyboardButton("تفعيل اشعار الرفع", callback_data="notif_promote_on"),
               InlineKeyboardButton("تعطيل اشعار الرفع", callback_data="notif_promote_off"))
    markup.add(InlineKeyboardButton("تفعيل اشعار الاشتراك", callback_data="notif_sub_on"),
               InlineKeyboardButton("تعطيل اشعار الاشتراك", callback_data="notif_sub_off"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("notif_"))
def toggle_notification(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    parts = call.data.split("_")
    notif_type = parts[1]
    state = True if parts[2] == "on" else False
    bot_settings[f"notify_{notif_type}"] = state
    save_json(SETTINGS_FILE, bot_settings)
    status_text = "مفعل ✅" if state else "معطل ❌"
    bot.answer_callback_query(call.id, f"تم {status_text} إشعار {notif_type}.")
    admin_notifications(call)

@bot.callback_query_handler(func=lambda call: call.data == "admin_media_settings")
def admin_media_settings(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>إعدادات الوسائط</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر القسم الذي تريد تعيين صورة أو فيديو له:</b>"
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("كليشة الترحيب", callback_data="media_set_welcome"),
        InlineKeyboardButton("كليشة إنشاء محتوى", callback_data="media_set_create"),
        InlineKeyboardButton("كليشة الأدوات والإعلانات", callback_data="media_set_tools"),
        InlineKeyboardButton("كليشة دردشة Gaski", callback_data="media_set_chat"),
        InlineKeyboardButton("كليشة لوحة التحكم", callback_data="media_set_admin"),
        InlineKeyboardButton("كليشة الاشتراك الإجباري", callback_data="media_set_force_sub"),
        InlineKeyboardButton("كليشة السورس", callback_data="media_set_source"),
        InlineKeyboardButton("كليشة اختيار نوع وسائط الإعلان", callback_data="media_set_ad_media"),
        InlineKeyboardButton("رجوع", callback_data="admin_panel")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("media_set_"))
def media_set_choice(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    key = call.data.replace("media_set_", "")
    text = f"<b>تعيين وسائط لـ {key}</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>هل تريد تعيين صورة أم فيديو؟</b>"
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton("صورة", callback_data=f"media_upload_{key}_photo"),
        InlineKeyboardButton("فيديو", callback_data=f"media_upload_{key}_video"),
        InlineKeyboardButton("رجوع", callback_data="admin_media_settings")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("media_upload_"))
def media_upload_choice(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    parts = call.data.split("_")
    media_type = parts[-1]
    key = "_".join(parts[2:-1])
    media_save_state[call.from_user.id] = {'key': key, 'type': media_type}
    text = f"<b>أرسل الـ{media_type} الآن</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>سيتم حفظ الوسائط وتعيينها.</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="admin_media_settings"))
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_templates")
def admin_templates(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>إعدادات الكلايش</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر القسم الذي تريد تعديل كليشته:</b>"
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("كليشة الترحيب", callback_data="tpl_welcome"),
        InlineKeyboardButton("كليشة لوحة التحكم", callback_data="tpl_admin"),
        InlineKeyboardButton("كليشة السورس", callback_data="tpl_source"),
        InlineKeyboardButton("كليشة الاشتراك الإجباري", callback_data="tpl_force_sub"),
        InlineKeyboardButton("كليشة اختيار نوع وسائط الإعلان", callback_data="tpl_ad_media"),
        InlineKeyboardButton("رجوع", callback_data="admin_panel")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("tpl_") and not call.data.startswith("tpl_del_") and not call.data.startswith("tpl_change_"))
def tpl_action(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    key = call.data.replace("tpl_", "")
    media_key_map = {"welcome": "welcome", "admin": "admin", "source": "source", "force_sub": "force_sub", "ad_media": "ad_media"}
    media_key = media_key_map.get(key, key)
    has_media = config_data["media"].get(media_key) is not None
    status = "موجودة ✅" if has_media else "غير موجودة ❌"
    text = f"<b>إدارة كليشة: {key}</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>↺ الحالة:</b> {status}\n\n<b>اختر الإجراء:</b>"
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("حذف الكليشة الحالية", callback_data=f"tpl_del_{key}"),
        InlineKeyboardButton("تغيير الكليشة", callback_data=f"tpl_change_{key}"),
        InlineKeyboardButton("رجوع", callback_data="admin_templates")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("tpl_del_"))
def tpl_delete(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    key = call.data.replace("tpl_del_", "")
    media_key_map = {"welcome": "welcome", "admin": "admin", "source": "source", "force_sub": "force_sub", "ad_media": "ad_media"}
    media_key = media_key_map.get(key, key)
    config_data["media"][media_key] = None
    save_config(config_data)
    bot.answer_callback_query(call.id, "تم حذف الكليشة بنجاح.")
    call.data = f"tpl_{key}"
    tpl_action(call)

@bot.callback_query_handler(func=lambda call: call.data.startswith("tpl_change_"))
def tpl_change(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    key = call.data.replace("tpl_change_", "")
    media_save_state[ADMIN_ID] = {'key': key, 'type': 'any'}
    text = "<b>أرسل الكليشة الجديدة الآن (صورة أو فيديو):</b>\n\n<b>ملاحظة: يجب أن يحتوي النص المرافق (Caption) على تاك للمستخدم.</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="admin_templates"))
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_channels")
def admin_channels(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>إدارة قنوات الاشتراك الإجباري</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر القناة للإدارة أو أضف قناة جديدة.</b>"
    markup = InlineKeyboardMarkup(row_width=1)
    channels = config_data.get("channels", [])
    for i, ch in enumerate(channels):
        markup.add(InlineKeyboardButton(f"{ch['name']}", callback_data=f"manage_ch_{i}"))
    markup.add(InlineKeyboardButton("إضافة قناة جديدة", callback_data="add_ch"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="admin_panel"))
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("manage_ch_"))
def manage_channel(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    try:
        idx = int(call.data.split("_")[2])
    except: return
    channels = config_data.get("channels", [])
    if idx >= len(channels): return
    ch = channels[idx]
    text = f"<b>إدارة القناة: {html.escape(ch['name'])}</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر الإجراء المطلوب:</b>"
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("دخول للقناة", url=f"https://t.me/{ch['id'].replace('@', '')}"),
        InlineKeyboardButton("حذف القناة", callback_data=f"del_ch_{idx}"),
        InlineKeyboardButton("رجوع", callback_data="admin_channels")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_ch_"))
def del_ch(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    try:
        idx = int(call.data.split("_")[2])
    except: return
    if idx < len(config_data["channels"]):
        config_data["channels"].pop(idx)
        save_config(config_data)
    bot.answer_callback_query(call.id, "تم حذف القناة.")
    admin_channels(call)

@bot.callback_query_handler(func=lambda call: call.data == "add_ch")
def add_ch(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>إضافة قناة جديدة</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>أرسل معرف القناة الآن (مثلاً: @MyChannel).</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="admin_channels"))
    send_or_edit(call, text, markup)
    msg = send_temp(call.message.chat.id, call.from_user.id, "<b>في انتظار معرف القناة...</b>", None, track=False)
    if msg:
        bot.register_next_step_handler(msg, save_new_channel, msg.message_id)

def save_new_channel(message, msg_id_to_delete):
    if not message: return
    safe_delete(message.chat.id, message.message_id)
    if message.from_user.id != ADMIN_ID: return
    if not message.text or message.text == "إلغاء": return
    safe_delete(message.chat.id, msg_id_to_delete)
    channel_input = message.text.strip()
    if not channel_input.startswith('@'): channel_input = '@' + channel_input
    for ch in config_data.get("channels", []):
        if ch['id'].lower() == channel_input.lower():
            return send_temp(message.chat.id, ADMIN_ID,
                             f"<b>هذه القناة مضافة مسبقاً:</b> {html.escape(ch['name'])}",
                             InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_channels")))
    try:
        chat = bot.get_chat(channel_input)
        channel_name = chat.title or channel_input
    except:
        channel_name = channel_input
    config_data["channels"].append({"id": channel_input, "name": channel_name})
    save_config(config_data)
    send_temp(message.chat.id, ADMIN_ID,
              f"<b>تم إضافة القناة للاشتراك الإجباري:</b> {html.escape(channel_name)}",
              InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_channels")))
    @bot.callback_query_handler(func=lambda call: call.data == "admin_broadcast")
def admin_broadcast(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>الإذاعة</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>أرسل الرسالة التي تريد إذاعتها لجميع المستخدمين.</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="admin_panel"))
    send_or_edit(call, text, markup)
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>في انتظار نص الإذاعة...</b>", None, track=False)
    if msg:
        bot.register_next_step_handler(msg, do_broadcast, msg.message_id)

def do_broadcast(message, msg_id_to_delete):
    if not message: return
    safe_delete(message.chat.id, message.message_id)
    if message.from_user.id != ADMIN_ID: return
    if not message.text or message.text == "إلغاء": return
    safe_delete(message.chat.id, msg_id_to_delete)
    success, failed = 0, 0
    safe_body = html.escape(message.text)
    msg = send_temp(message.chat.id, ADMIN_ID, "<b>جاري الإذاعة...</b>", track=False)
    for uid in list(user_settings.keys()):
        try:
            bot.send_message(uid, f"<b>إعلان من المطور:</b>\n\n{safe_body}", parse_mode='HTML')
            success += 1
            time.sleep(0.05)
        except:
            failed += 1
    if msg:
        try:
            bot.edit_message_text(f"<b>تم الإرسال لـ {success} مستخدم.\nفشل لـ {failed}.</b>",
                                  chat_id=message.chat.id, message_id=msg.message_id,
                                  reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_panel")),
                                  parse_mode='HTML')
        except Exception as e:
            print(f"[broadcast result fail] {e}")

# ==========================================
# 8. المحظورين والأزرار المخصصة
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data == "admin_banned")
def admin_banned(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>إعدادات المحظورين</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر الإجراء المطلوب:</b>"
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("حظر مستخدم", callback_data="ban_user"),
        InlineKeyboardButton("إلغاء حظر مستخدم", callback_data="unban_user"),
        InlineKeyboardButton("عرض عدد المحظورين", callback_data="show_banned"),
        InlineKeyboardButton("رجوع", callback_data="admin_panel")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data == "ban_user")
def ban_user(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>حظر مستخدم</b>\n\n<b>أرسل آيدي المستخدم أو معرفه (@username) لحظره:</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned"))
    send_or_edit(call, text, markup)
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>في انتظار الآيدي أو المعرف...</b>", None, track=False)
    if msg:
        bot.register_next_step_handler(msg, process_ban_user, msg.message_id)

def process_ban_user(message, msg_id_to_delete):
    if not message: return
    safe_delete(message.chat.id, message.message_id)
    if message.from_user.id != ADMIN_ID: return
    if not message.text or message.text == "إلغاء": return
    safe_delete(message.chat.id, msg_id_to_delete)
    target = message.text.strip()
    try:
        if target.startswith('@'):
            chat = bot.get_chat(target)
            uid = str(chat.id)
            name = chat.first_name or "مستخدم"
            username = target
        else:
            uid = target
            name = "مستخدم محظور"
            username = "لا يوجد"
        banned_users[uid] = {"name": name, "username": username}
        save_json(BANNED_FILE, banned_users)
        send_temp(message.chat.id, ADMIN_ID,
                  f"<b>تم حظر المستخدم:</b> {html.escape(name)} (الآيدي: <code>{uid}</code>)",
                  InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))
    except Exception as e:
        send_temp(message.chat.id, ADMIN_ID,
                  f"<b>خطأ في العثور على المستخدم:</b> {html.escape(str(e))}",
                  InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))

@bot.callback_query_handler(func=lambda call: call.data == "unban_user")
def unban_user(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>إلغاء حظر</b>\n\n<b>أرسل آيدي المستخدم لحذفه من قائمة المحظورين:</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned"))
    send_or_edit(call, text, markup)
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>في انتظار الآيدي...</b>", None, track=False)
    if msg:
        bot.register_next_step_handler(msg, process_unban_user, msg.message_id)

def process_unban_user(message, msg_id_to_delete):
    if not message: return
    safe_delete(message.chat.id, message.message_id)
    if message.from_user.id != ADMIN_ID: return
    if not message.text or message.text == "إلغاء": return
    safe_delete(message.chat.id, msg_id_to_delete)
    uid = message.text.strip()
    if uid in banned_users:
        del banned_users[uid]
        save_json(BANNED_FILE, banned_users)
        send_temp(message.chat.id, ADMIN_ID,
                  f"<b>تم إلغاء حظر المستخدم:</b> <code>{uid}</code>",
                  InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))
    else:
        send_temp(message.chat.id, ADMIN_ID, "<b>هذا المستخدم غير موجود في قائمة المحظورين.</b>",
                  InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned")))

@bot.callback_query_handler(func=lambda call: call.data == "show_banned")
def show_banned(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    if not banned_users:
        text = "<b>قائمة المحظورين فارغة.</b>"
    else:
        text = "<b>قائمة المحظورين:</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
        for uid, data in banned_users.items():
            text += f"<b>↺ الاسم:</b> {html.escape(str(data.get('name','')))}<b>  ↺ الآيدي:</b> <code>{uid}</code>\n"
        text += f"\n<b>↺ العدد الإجمالي:</b> <code>{len(banned_users)}</code>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_banned"))
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_custom_buttons")
def admin_custom_buttons(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    text = "<b>الأزرار المخصصة</b>\n<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n<b>اختر الإجراء المطلوب:</b>"
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("إنشاء زر جديد", callback_data="create_custom_btn"),
        InlineKeyboardButton("حذف زر", callback_data="delete_custom_btn"),
        InlineKeyboardButton("رجوع", callback_data="admin_panel")
    )
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data == "create_custom_btn")
def create_custom_btn(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    button_builder_state[ADMIN_ID] = {'step': 'waiting_btn_name'}
    text = "<b>إنشاء زر جديد</b>\n\n<b>الخطوة 1/2: أرسل اسم الزر:</b>"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_custom_buttons"))
    send_or_edit(call, text, markup)
    msg = send_temp(call.message.chat.id, ADMIN_ID, "<b>في انتظار اسم الزر...</b>", None, track=False)
    if msg:
        bot.register_next_step_handler(msg, process_btn_name, msg.message_id)

def process_btn_name(message, msg_id_to_delete):
    if not message: return
    safe_delete(message.chat.id, message.message_id)
    if message.from_user.id != ADMIN_ID or ADMIN_ID not in button_builder_state: return
    if not message.text or message.text == "إلغاء": return
    safe_delete(message.chat.id, msg_id_to_delete)
    button_builder_state[ADMIN_ID]['name'] = message.text.strip()
    button_builder_state[ADMIN_ID]['step'] = 'waiting_btn_url'
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_custom_buttons"))
    msg = send_temp(message.chat.id, ADMIN_ID, "<b>الخطوة 2/2: أرسل الرابط (يبدأ بـ http أو tg):</b>", markup, track=False)
    if msg:
        bot.register_next_step_handler(msg, process_btn_url, msg.message_id)

def process_btn_url(message, msg_id_to_delete):
    if not message: return
    safe_delete(message.chat.id, message.message_id)
    if message.from_user.id != ADMIN_ID or ADMIN_ID not in button_builder_state: return
    if not message.text or message.text == "إلغاء": return
    url = message.text.strip()
    if not (url.startswith("http://") or url.startswith("https://") or url.startswith("tg://")):
        return send_temp(message.chat.id, ADMIN_ID, "<b>الرابط غير صحيح.</b>",
                         InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_custom_buttons")))
    safe_delete(message.chat.id, msg_id_to_delete)
    name = button_builder_state[ADMIN_ID]['name']
    btn_id = str(int(time.time()))
    custom_buttons[btn_id] = {"text": name, "url": url}
    save_json(CUSTOM_BTNS_FILE, custom_buttons)
    del button_builder_state[ADMIN_ID]
    send_temp(message.chat.id, ADMIN_ID, f"<b>تم إنشاء الزر بنجاح ✅</b>",
              InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_custom_buttons")))

@bot.callback_query_handler(func=lambda call: call.data == "delete_custom_btn")
def delete_custom_btn(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    if not custom_buttons:
        return send_or_edit(call, "<b>لا توجد أزرار مخصصة للحذف.</b>",
                            InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_custom_buttons")))
    markup = InlineKeyboardMarkup(row_width=1)
    for btn_id, btn_data in custom_buttons.items():
        markup.add(InlineKeyboardButton(btn_data['text'], callback_data=f"confirm_del_btn_{btn_id}"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="admin_custom_buttons"))
    send_or_edit(call, "<b>اختر الزر الذي تريد حذفه:</b>", markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("confirm_del_btn_"))
def confirm_delete_btn(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    btn_id = call.data.replace("confirm_del_btn_", "")
    text = "<b>تأكيد الحذف</b>\n\n<b>هل أنت متأكد من حذف الزر؟</b>"
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton("نعم، احذف", callback_data=f"execute_del_btn_{btn_id}"),
        InlineKeyboardButton("إلغاء", callback_data="admin_custom_buttons"))
    send_or_edit(call, text, markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("execute_del_btn_"))
def execute_delete_btn(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if call.from_user.id != ADMIN_ID: return
    btn_id = call.data.replace("execute_del_btn_", "")
    if btn_id in custom_buttons:
        del custom_buttons[btn_id]
        save_json(CUSTOM_BTNS_FILE, custom_buttons)
    bot.answer_callback_query(call.id, "تم حذف الزر بنجاح.")
    call.data = "admin_custom_buttons"
    admin_custom_buttons(call)

# ==========================================
# 9. إنشاء المحتوى
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data == "menu_create")
def menu_create(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton("إرسال صورة", callback_data="send_photo_mode"),
        InlineKeyboardButton("إرسال فيديو", callback_data="send_video_mode"),
        InlineKeyboardButton("إرسال متحركة", callback_data="send_animation_mode"),
        InlineKeyboardButton("رجوع", callback_data="section_production"))
    send_or_edit(call, MENU_TEXTS["menu_create"], markup, media_key="create")

@bot.callback_query_handler(func=lambda call: call.data == "send_photo_mode")
def trigger_photo_mode(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    image_gen_state[call.from_user.id] = {'step': 'waiting_for_photo'}
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="menu_create"))
    send_or_edit(call, MENU_TEXTS["waiting_for_photo"], markup, media_key="create")

@bot.callback_query_handler(func=lambda call: call.data == "send_video_mode")
def trigger_video_mode(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    video_gen_state[call.from_user.id] = {'step': 'waiting_for_video'}
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="menu_create"))
    send_or_edit(call, MENU_TEXTS["waiting_for_video"], markup, media_key="create")

@bot.callback_query_handler(func=lambda call: call.data == "send_animation_mode")
def trigger_animation_mode(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    video_gen_state[call.from_user.id] = {'step': 'waiting_for_animation'}
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء والرجوع", callback_data="menu_create"))
    send_or_edit(call, MENU_TEXTS["waiting_for_animation"], markup, media_key="create")

# ==========================================
# 10. الإعلانات والدردشة
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data == "menu_tools")
def menu_tools(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("إنشاء إعلان ترويجي", callback_data="start_ad_builder"),
        InlineKeyboardButton("حقوق النشر الصوتي", callback_data="start_audio_edit"),
        InlineKeyboardButton("رجوع", callback_data="section_production"))
    send_or_edit(call, MENU_TEXTS["menu_tools"], markup, media_key="tools")

@bot.callback_query_handler(func=lambda call: call.data == "start_chat_gaski")
def start_gaski_chat(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    chat_state[call.from_user.id] = True
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("إنهاء الدردشة", callback_data="section_production"))
    send_or_edit(call, MENU_TEXTS["start_chat_gaski"], markup, media_key="chat")

@bot.message_handler(func=lambda m: m.from_user.id in chat_state, content_types=['text', 'photo'])
def handle_chat_message(message):
    if message.text and message.text.startswith('/'): return
    uid = message.from_user.id
    if not bot_settings.get("contact_enabled", True):
        return send_temp(message.chat.id, uid, "<b>عذراً، تم تعطيل التواصل من قبل المطور مؤقتاً.</b>",
                         InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_production")))
    safe_delete(message.chat.id, message.message_id)
    clear_temp(message.chat.id, uid)
    msg = send_temp(message.chat.id, uid, "<b>يفكر...</b>", track=False)

    try:
        content = []
        if message.photo:
            file_info = bot.get_file(message.photo[-1].file_id)
            downloaded_file = bot.download_file(file_info.file_path)
            base64_image = base64.b64encode(downloaded_file).decode('utf-8')
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}})
            user_text = message.caption if message.caption else "ماذا في هذه الصورة؟"
        else:
            user_text = message.text or ""
        system_instruction = "أنت مساعد ذكي. استخدم دائماً النجوم المزدوجة (**النص**) لجعل الكلمات المهمة بخط عريض. اكتب باللغة العربية بأسلوب واضح ومختصر."
        content.append({"type": "text", "text": user_text})

        res = client.chat.completions.create(
            messages=[{"role": "system", "content": system_instruction},
                      {"role": "user", "content": content}],
            model=GROQ_MODEL, max_tokens=500)
        answer = res.choices[0].message.content
        formatted_answer = format_ai_response(answer)

        if msg: safe_delete(message.chat.id, msg.message_id)
        sent_reply = bot.send_message(message.chat.id, formatted_answer,
                                       reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("إنهاء الدردشة", callback_data="section_production")),
                                       parse_mode='HTML')
        track_temp(uid, sent_reply.message_id)
    except Exception as e:
        if msg: safe_delete(message.chat.id, msg.message_id)
        try: bot.send_message(message.chat.id, f"<b>خطأ:</b> {html.escape(str(e))}", parse_mode='HTML')
        except: bot.send_message(message.chat.id, f"خطأ: {e}")

@bot.callback_query_handler(func=lambda call: call.data == "show_source")
def show_source(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    try: dev_name = bot.get_chat(ADMIN_ID).first_name or "Developer"
    except: dev_name = "Developer"
    ch_id = user_channels.get(str(call.from_user.id))
    text = "<b>[ SYSTEM INFO ]</b>\n\n"
    if ch_id:
        try:
            ch = bot.get_chat(ch_id)
            text += f"<b>Channel:</b> {html.escape(ch.title or '')}\n<b>ID:</b> <code>{ch.id}</code>\n\n"
        except: pass
    text += f"<b>Developer:</b> {html.escape(dev_name)}\n<b>Bot:</b> @{bot.get_me().username}"
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="section_system"))
    send_or_edit(call, text, markup, media_key="source")

@bot.callback_query_handler(func=lambda call: call.data == "leave_channel")
def leave_channel(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    if str(call.from_user.id) in user_channels:
        del user_channels[str(call.from_user.id)]
        save_json("user_channels.json", user_channels)
    bot.answer_callback_query(call.id, "تم فك الارتباط.")
    section_channels(call)

# ==========================================
# 11. المعالج الشامل للوسائط
# ==========================================
@bot.message_handler(content_types=['photo', 'video', 'video_note', 'animation'])
def handle_media(message):
    uid = message.from_user.id

    if uid in chat_state:
        return

    if uid == ADMIN_ID and uid in media_save_state:
        state = media_save_state[uid]
        key = state['key']
        mtype = state['type']
        file_id = None

        if mtype == "photo" and message.photo:
            file_id = message.photo[-1].file_id
        elif mtype == "video":
            if message.video: file_id = message.video.file_id
            elif message.video_note: file_id = message.video_note.file_id
            elif message.animation: file_id = message.animation.file_id

        if not file_id and mtype == "any":
            if message.photo: file_id = message.photo[-1].file_id
            elif message.video: file_id = message.video.file_id
            elif message.video_note: file_id = message.video_note.file_id
            elif message.animation: file_id = message.animation.file_id

        if not file_id:
            safe_delete(message.chat.id, message.message_id)
            return send_temp(message.chat.id, uid, "<b>نوع الملف غير صحيح.</b>",
                             InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_media_settings")))

        if mtype == "any":
            text_content = message.caption if message.caption else message.text
            if not text_content or "tg://user?id=" not in text_content:
                safe_delete(message.chat.id, message.message_id)
                return send_temp(message.chat.id, uid,
                                 "<b>عذراً، يجب أن يحتوي النص المرافق على تاك للمستخدم.</b>",
                                 InlineKeyboardMarkup().add(InlineKeyboardButton("إلغاء", callback_data="admin_templates")))

        config_data["media"][key] = file_id
        save_config(config_data)
        del media_save_state[uid]
        safe_delete(message.chat.id, message.message_id)
        send_temp(message.chat.id, uid, "<b>تم حفظ الوسائط بنجاح ✅</b>",
                  InlineKeyboardMarkup().add(InlineKeyboardButton("رجوع", callback_data="admin_media_settings")))
        return

# ==========================================
# 12. معالج كولباك تشخيصي احتياطي (في النهاية)
# ==========================================
@bot.callback_query_handler(func=lambda call: True)
def fallback_callback(call):
    print(f"⚠️ [UNHANDLED CALLBACK] data='{call.data}' from={call.from_user.id}")
    try: bot.answer_callback_query(call.id, "هذا الزر غير مفعّل حالياً.", show_alert=False)
    except: pass

# ==========================================
# 13. التشغيل
# ==========================================
if __name__ == "__main__":
    print(f"Red World Bot v{BOT_VERSION} is running...")
    try:
        bot.remove_webhook()
        print("Webhook removed successfully.")
    except Exception as e:
        print(f"remove_webhook warning: {e}")
    print("Starting infinity polling...")
    bot.infinity_polling(timeout=60, long_polling_timeout=60)
