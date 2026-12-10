import os
import io
import json
import time
import base64
import threading
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from groq import Groq
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, TIT2, TPE1, error as ID3Error
from PIL import Image

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "8180650384:AAGh6dX7m6uYDrkK0HCZKRiJxVBTdx18tjY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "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")
ADMIN_ID = 8456056018
FORCE_CHANNELS = ["@Eror_7", "@lb2_c"]
CHANNEL_NAME = "عالم الأحمر | Red world"
CHANNEL_LINK = "https://t.me/Eror_7"

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = Groq(api_key=GROQ_API_KEY)
BOT_USERNAME = bot.get_me().username
BOT_ID = bot.get_me().id

DB_FILE = "user_channels.json"
STATS_FILE = "stats.json"
SCHEDULE_FILE = "scheduled_posts.json"

audio_edit_state = {}
pending_audio_merge = {}
ad_builder_state = {}
schedule_wait_state = {}
user_settings = {}
generated_texts = {}
pending_posts = {}
saved_images = {}
scheduled_timers = {}


def load_json(file, default=None):
    if default is None:
        default = {}
    if os.path.exists(file):
        try:
            with open(file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


user_channels = load_json(DB_FILE, {})
stats = load_json(STATS_FILE, {"published_count": 0})
if "published_count" not in stats:
    stats["published_count"] = 0

scheduled_posts = load_json(SCHEDULE_FILE, {})


def get_default_settings():
    return {
        "status": "ON",
        "text_only_mode": False,
        "category": "فلسفي",
        "language": "مختلط",
        "add_hashtags": True,
        "hashtags": "#RedWorld #عالم_الأحمر",
    }


def convert_to_jpg(image_bytes):
    try:
        img = Image.open(io.BytesIO(image_bytes))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img.thumbnail((300, 300))
        output = io.BytesIO()
        img.save(output, format="JPEG", quality=80)
        return output.getvalue()
    except Exception:
        return image_bytes


def rebuild_audio_with_cover(original_audio_bytes, cover_bytes):
    try:
        audio_buffer = io.BytesIO(original_audio_bytes)
        audio = MP3(audio_buffer, ID3=ID3)
        try:
            audio.delete()
        except ID3Error:
            pass
        audio.add_tags()
        audio.tags.add(TIT2(encoding=3, text=CHANNEL_NAME))
        audio.tags.add(TPE1(encoding=3, text="@Eror_7"))
        cover_data_jpg = convert_to_jpg(cover_bytes)
        audio.tags.add(
            APIC(
                encoding=3,
                mime="image/jpeg",
                type=3,
                desc="Cover",
                data=cover_data_jpg,
            )
        )
        audio.save(audio_buffer)
        audio_buffer.seek(0)
        return audio_buffer.getvalue(), cover_data_jpg
    except Exception:
        return original_audio_bytes, convert_to_jpg(cover_bytes)


def check_subscription(user_id):
    for channel in FORCE_CHANNELS:
        try:
            member = bot.get_chat_member(channel, user_id)
            if member.status not in ["member", "administrator", "creator"]:
                return False
        except Exception:
            return False
    return True


def send_force_sub_message(chat_id):
    text = (
        "<b>⟨ بوابة عالم الأحمر ⟩</b>\n\n"
        "<blockquote>للوصول إلى النظام، يجب الانضمام إلى قنواتنا:\n\n"
        "🔴 @Eror_7\n🔴 @lb2_c</blockquote>\n\n"
        "<i>بعد الاشتراك، اضغط على زر التحقق.</i>"
    )
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton("اشترك في القناة الأولى", url="https://t.me/Eror_7"),
        InlineKeyboardButton("اشترك في القناة الثانية", url="https://t.me/lb2_c"),
        InlineKeyboardButton("تحقق من الاشتراك ✅", callback_data="check_sub"),
    )
    bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")


def build_prompt_instruction(category, language, mode="short"):
    if language == "مختلط":
        lang_rule = "جملة عربية واحدة قصيرة ثم ترجمتها الإنجليزية في سطر منفصل"
    elif language == "إنجليزي":
        lang_rule = "باللغة الإنجليزية فقط"
    else:
        lang_rule = "باللغة العربية فقط"

    length_rule = (
        "عبارة مفصلة من 3 إلى 4 أسطر"
        if mode == "long"
        else "عبارة قصيرة جداً من سطر واحد أو سطرين للمزدوج"
    )
    return f"اكتب {length_rule} بأسلوب {category} ({lang_rule}). بدون إيموجي وبدون علامات نجمة."


def execute_publish(post_data):
    channel = post_data.get("channel")
    if not channel:
        raise ValueError("القناة غير محددة")
    post_type = post_data.get("type", "text")
    caption = post_data.get("caption", "")

    if post_type == "photo":
        bot.send_photo(channel, post_data["file_id"], caption=caption, parse_mode="HTML")
    elif post_type == "audio_post":
        audio_bytes = base64.b64decode(post_data["audio_b64"])
        audio_buf = io.BytesIO(audio_bytes)
        audio_buf.name = "track.mp3"
        thumb_bytes = base64.b64decode(post_data["thumb_b64"]) if post_data.get("thumb_b64") else None
        bot.send_audio(
            channel,
            audio_buf,
            caption=caption,
            title=CHANNEL_NAME,
            performer="@Eror_7",
            thumb=thumb_bytes,
            parse_mode="HTML",
        )
    else:
        bot.send_message(channel, caption, parse_mode="HTML")

    stats["published_count"] += 1
    save_json(STATS_FILE, stats)


def run_scheduled_post(post_id):
    item = scheduled_posts.get(post_id)
    if not item:
        return
    try:
        execute_publish(item)
        if item.get("notify_chat_id"):
            bot.send_message(item["notify_chat_id"], "✅ تم نشر المنشور المجدول بنجاح.")
    except Exception as e:
        if item.get("notify_chat_id"):
            bot.send_message(item["notify_chat_id"], f"❌ فشل نشر المنشور المجدول: {e}")
    finally:
        scheduled_posts.pop(post_id, None)
        scheduled_timers.pop(post_id, None)
        save_json(SCHEDULE_FILE, scheduled_posts)


def restore_schedules_on_startup():
    now = time.time()
    for post_id, item in list(scheduled_posts.items()):
        delay = max(1.0, item.get("run_at", now) - now)
        timer = threading.Timer(delay, run_scheduled_post, args=(post_id,))
        timer.daemon = True
        timer.start()
        scheduled_timers[post_id] = timer
@bot.message_handler(commands=["start", "panel"])
def send_welcome(message):
    user_id = message.from_user.id
    if user_id != ADMIN_ID and not check_subscription(user_id):
        return send_force_sub_message(message.chat.id)
    if user_id not in user_settings:
        user_settings[user_id] = get_default_settings()

    welcome_text = (
        "<b>⟨ مرحباً بك في R W | Bot ⟩</b>\n\n"
        "هذا البوت مخصص لإدارة قنوات تيليجرام باحترافية."
    )
    markup = InlineKeyboardMarkup(row_width=1).add(
        InlineKeyboardButton(
            "1. إضافة البوت لقناتك (مشرف)",
            url=f"https://t.me/{BOT_USERNAME}?startchannel=true",
        ),
        InlineKeyboardButton("2. التحقق من الرفع (فحص تلقائي)", callback_data="verify_channel"),
        InlineKeyboardButton("المبرمج", url=f"tg://user?id={ADMIN_ID}"),
    )
    if user_id == ADMIN_ID or str(user_id) in user_channels:
        markup.add(InlineKeyboardButton("فتح لوحة التحكم", callback_data="main_menu"))
    bot.send_message(message.chat.id, welcome_text, reply_markup=markup, parse_mode="HTML")


@bot.callback_query_handler(func=lambda call: call.data == "check_sub")
def check_sub(call):
    if check_subscription(call.from_user.id):
        bot.answer_callback_query(call.id, "✅ تم التحقق بنجاح! أهلاً بك.", show_alert=True)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        send_welcome(call.message)
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك في جميع القنوات بعد.", show_alert=True)


@bot.callback_query_handler(func=lambda call: call.data == "verify_channel")
def verify_channel(call):
    bot.answer_callback_query(call.id, "جاري الفحص...")
    channel_id = user_channels.get(str(call.from_user.id))
    if not channel_id:
        msg = bot.send_message(call.message.chat.id, "⚠️ يرجى إرسال معرف القناة (مثال: @Eror_7):")
        bot.register_next_step_handler(msg, manual_verify, call.from_user.id)
    else:
        perform_verification(call.message.chat.id, call.from_user.id, channel_id)


def manual_verify(message, user_id):
    channel_input = (message.text or "").strip()
    if not channel_input:
        bot.send_message(message.chat.id, "❌ يرجى إرسال معرف صالح.")
        return
    if not channel_input.startswith("@") and not channel_input.lstrip("-").isdigit():
        channel_input = "@" + channel_input
    user_channels[str(user_id)] = channel_input
    save_json(DB_FILE, user_channels)
    perform_verification(message.chat.id, user_id, channel_input)


def perform_verification(chat_id, user_id, channel_id):
    msg_loading = bot.send_message(chat_id, "⏳ جاري فحص القناة...")
    try:
        chat_info = bot.get_chat(channel_id)
        bot_member = bot.get_chat_member(channel_id, BOT_ID)
        if bot_member.status in ["administrator", "creator"] and bot_member.can_post_messages:
            success_text = (
                "<b>⟨ نتيجة الفحص ⟩</b>\n\n"
                f"<blockquote><b>الحالة:</b> ✅ ناجح\n"
                f"<b>القناة:</b> {chat_info.title}\n"
                "<b>الصلاحيات:</b> مشرف + يملك صلاحية النشر.</blockquote>"
            )
            markup = InlineKeyboardMarkup().add(
                InlineKeyboardButton("فتح لوحة التحكم", callback_data="main_menu")
            )
            bot.edit_message_text(
                success_text,
                chat_id=chat_id,
                message_id=msg_loading.message_id,
                reply_markup=markup,
                parse_mode="HTML",
            )
        else:
            bot.edit_message_text(
                "❌ البوت ليس مشرفاً أو لا يملك صلاحية النشر.",
                chat_id=chat_id,
                message_id=msg_loading.message_id,
            )
    except Exception as e:
        bot.edit_message_text(f"❌ حدث خطأ: {e}", chat_id=chat_id, message_id=msg_loading.message_id)


@bot.message_handler(content_types=["new_chat_members"])
def bot_added_to_channel(message):
    for member in message.new_chat_members:
        if member.id == BOT_ID:
            adder_id = message.from_user.id
            channel_identifier = f"@{message.chat.username}" if message.chat.username else str(message.chat.id)
            user_channels[str(adder_id)] = channel_identifier
            save_json(DB_FILE, user_channels)
            try:
                bot.send_message(
                    adder_id,
                    f"✅ تمت إضافة البوت إلى القناة: {message.chat.title}\nيرجى الضغط على (التحقق من الرفع).",
                    parse_mode="HTML",
                )
            except Exception:
                pass


def get_main_panel(user_id):
    settings = user_settings.get(user_id, get_default_settings())
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton(
            "تعطيل النشر" if settings["status"] == "ON" else "تفعيل النشر",
            callback_data="toggle_status",
        ),
        InlineKeyboardButton(
            "تعطيل النشر النصي" if settings["text_only_mode"] else "تفعيل النشر النصي",
            callback_data="toggle_text_mode",
        ),
        InlineKeyboardButton("فئات العبارات", callback_data="menu_categories"),
        InlineKeyboardButton(f"اللغة: {settings['language']}", callback_data="menu_lang"),
        InlineKeyboardButton("عبارات طويلة", callback_data="generate_long_text"),
        InlineKeyboardButton("عبارات مختصرة", callback_data="generate_short_text"),
        InlineKeyboardButton("إنشاء إعلان ترويجي", callback_data="start_ad_builder"),
        InlineKeyboardButton("حقوق النشر الصوتي", callback_data="start_audio_edit"),
        InlineKeyboardButton("التقرير الأسبوعي", callback_data="show_stats"),
        InlineKeyboardButton("السورس", callback_data="show_source"),
        InlineKeyboardButton("مغادرة القناة", callback_data="leave_channel"),
    )
    return markup


@bot.callback_query_handler(func=lambda call: call.data == "main_menu")
def main_menu(call):
    try:
        bot.edit_message_text(
            "<b>مرحباً بك في لوحة التحكم</b>",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=get_main_panel(call.from_user.id),
            parse_mode="HTML",
        )
    except Exception:
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "<b>مرحباً بك في لوحة التحكم</b>",
            reply_markup=get_main_panel(call.from_user.id),
            parse_mode="HTML",
        )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "toggle_status")
def toggle_status(call):
    settings = user_settings.get(call.from_user.id, get_default_settings())
    settings["status"] = "OFF" if settings["status"] == "ON" else "ON"
    user_settings[call.from_user.id] = settings
    bot.edit_message_reply_markup(
        call.message.chat.id, call.message.message_id, reply_markup=get_main_panel(call.from_user.id)
    )
    bot.answer_callback_query(
        call.id, text=f"حالة النشر: {'مفعل' if settings['status'] == 'ON' else 'معطل'}"
    )


@bot.callback_query_handler(func=lambda call: call.data == "toggle_text_mode")
def toggle_text_mode(call):
    settings = user_settings.get(call.from_user.id, get_default_settings())
    settings["text_only_mode"] = not settings["text_only_mode"]
    user_settings[call.from_user.id] = settings
    bot.edit_message_reply_markup(
        call.message.chat.id, call.message.message_id, reply_markup=get_main_panel(call.from_user.id)
    )
    bot.answer_callback_query(
        call.id, text=f"النشر النصي: {'مفعل' if settings['text_only_mode'] else 'معطل'}"
    )


@bot.callback_query_handler(func=lambda call: call.data == "menu_lang")
def menu_lang(call):
    markup = InlineKeyboardMarkup(row_width=3).add(
        InlineKeyboardButton("عربي", callback_data="lang_عربي"),
        InlineKeyboardButton("إنجليزي", callback_data="lang_إنجليزي"),
        InlineKeyboardButton("مختلط", callback_data="lang_مختلط"),
        InlineKeyboardButton("رجوع", callback_data="main_menu"),
    )
    bot.edit_message_text(
        "<b>اختر اللغة:</b>",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=markup,
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("lang_"))
def set_lang(call):
    settings = user_settings.get(call.from_user.id, get_default_settings())
    settings["language"] = call.data.replace("lang_", "", 1)
    user_settings[call.from_user.id] = settings
    bot.edit_message_text(
        "<b>تم تحديث اللغة.</b>",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=get_main_panel(call.from_user.id),
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data == "menu_categories")
def menu_categories(call):
    categories = [
        "حزين", "تفاؤل", "فلسفي", "غامض",
        "أمل", "سخرية", "عتاب", "تحدي",
        "ندم", "صمت", "ذكرى", "صمود",
    ]
    markup = InlineKeyboardMarkup(row_width=2)
    for cat in categories:
        markup.add(InlineKeyboardButton(cat, callback_data=f"cat_{cat}"))
    markup.add(InlineKeyboardButton("رجوع", callback_data="main_menu"))
    bot.edit_message_text(
        "<b>اختر الفئة:</b>",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=markup,
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("cat_"))
def set_cat(call):
    settings = user_settings.get(call.from_user.id, get_default_settings())
    settings["category"] = call.data.replace("cat_", "", 1)
    user_settings[call.from_user.id] = settings
    bot.edit_message_text(
        "<b>تم تحديث الفئة.</b>",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=get_main_panel(call.from_user.id),
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data in ["generate_long_text", "generate_short_text"])
def generate_text(call):
    settings = user_settings.get(call.from_user.id, get_default_settings())
    bot.answer_callback_query(call.id, "جاري التوليد...")
    mode = "long" if call.data == "generate_long_text" else "short"
    prompt = build_prompt_instruction(settings["category"], settings["language"], mode=mode)
    try:
        res = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="qwen/qwen3.8-27b",
            max_tokens=500,
        )
        raw_text = res.choices[0].message.content.strip().replace("*", "")
        if settings.get("add_hashtags") and settings.get("hashtags"):
            raw_text = f"{raw_text}\n\n{settings['hashtags']}"
        msg_id = f"{call.from_user.id}_{int(time.time() * 1000)}"
        generated_texts[msg_id] = {
            "raw": raw_text,
            "bold": False,
            "italic": False,
            "strike": False,
            "quote": False,
        }
        send_formatting_panel(call.message.chat.id, msg_id)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
    except Exception as e:
        bot.send_message(call.message.chat.id, f"خطأ: {e}")


def format_text_with_flags(data):
    text = data["raw"]
    if data["strike"]:
        text = f"<s>{text}</s>"
    if data["italic"]:
        text = f"<i>{text}</i>"
    if data["bold"]:
        text = f"<b>{text}</b>"
    if data["quote"]:
        text = f"<blockquote>{text}</blockquote>"
    return text


def send_formatting_panel(chat_id, msg_id):
    data = generated_texts[msg_id]
    text = format_text_with_flags(data)
    markup = InlineKeyboardMarkup(row_width=3).add(
        InlineKeyboardButton("غامق [مفعل]" if data["bold"] else "غامق", callback_data=f"fmt_bold_{msg_id}"),
        InlineKeyboardButton("مائل [مفعل]" if data["italic"] else "مائل", callback_data=f"fmt_italic_{msg_id}"),
        InlineKeyboardButton("مشطوب [مفعل]" if data["strike"] else "مشطوب", callback_data=f"fmt_strike_{msg_id}"),
        InlineKeyboardButton("اقتباس [مفعل]" if data["quote"] else "اقتباس", callback_data=f"fmt_quote_{msg_id}"),
        InlineKeyboardButton("نشر في القناة", callback_data=f"fmt_publish_{msg_id}"),
        InlineKeyboardButton("إلغاء", callback_data=f"fmt_cancel_{msg_id}"),
    )
    bot.send_message(chat_id, f"معاينة النص:\n\n{text}", reply_markup=markup, parse_mode="HTML")


@bot.callback_query_handler(func=lambda call: call.data.startswith("fmt_"))
def formatting_handler(call):
    parts = call.data.split("_", 2)
    if len(parts) < 3:
        return
    _, action, msg_id = parts
    if msg_id not in generated_texts:
        return bot.answer_callback_query(call.id, "انتهت صلاحية النص", show_alert=True)
    data = generated_texts[msg_id]

    if action == "cancel":
        generated_texts.pop(msg_id, None)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "<b>مرحباً بك في لوحة التحكم</b>",
            reply_markup=get_main_panel(call.from_user.id),
            parse_mode="HTML",
        )
    elif action == "publish":
        target_channel = user_channels.get(str(call.from_user.id))
        if not target_channel:
            return bot.answer_callback_query(
                call.id, "⚠️ يرجى التحقق من رفع البوت أولاً.", show_alert=True
            )
        formatted = format_text_with_flags(data)
        post_id = f"p_{int(time.time() * 1000)}"
        pending_posts[post_id] = {
            "type": "text",
            "caption": formatted,
            "channel": target_channel,
        }
        markup = InlineKeyboardMarkup(row_width=3).add(
            InlineKeyboardButton("نشر الآن", callback_data=f"confirm_{post_id}"),
            InlineKeyboardButton("جدولة", callback_data=f"schedule_{post_id}"),
            InlineKeyboardButton("إلغاء", callback_data=f"cancel_{post_id}"),
        )
        bot.edit_message_text(
            f"<b>معاينة قبل النشر:</b>\n\n{formatted}",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=markup,
            parse_mode="HTML",
        )
    else:
        if action in ["bold", "italic", "strike", "quote"]:
            data[action] = not data[action]
        send_formatting_panel(call.message.chat.id, msg_id)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
@bot.callback_query_handler(func=lambda call: call.data == "start_ad_builder")
def start_ad_builder(call):
    ad_builder_state[call.from_user.id] = {
        "step": "type",
        "media_file_id": None,
        "media_kind": None,
        "add_blur": False,
        "group_type": None,
        "group_link": None,
        "user_id_handle": None,
        "custom_text": None,
        "channel_username": None,
    }
    markup = InlineKeyboardMarkup(row_width=3).add(
        InlineKeyboardButton("Furry", callback_data="ad_type_furry"),
        InlineKeyboardButton("Tumblr", callback_data="ad_type_tumblr"),
        InlineKeyboardButton("Mixed", callback_data="ad_type_mixed"),
    )
    bot.edit_message_text(
        "<b>السؤال 1:</b> نوع المجموعة؟",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=markup,
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("ad_type_"))
def ad_type(call):
    uid = call.from_user.id
    if uid not in ad_builder_state:
        return
    ad_builder_state[uid]["group_type"] = call.data.replace("ad_type_", "", 1)
    ad_builder_state[uid]["step"] = "has_channel"
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton("نعم", callback_data="ad_has_channel_yes"),
        InlineKeyboardButton("لا", callback_data="ad_has_channel_no"),
    )
    bot.edit_message_text(
        "<b>السؤال 2:</b> هل لديك قناة؟",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=markup,
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data == "ad_has_channel_yes")
def ad_ch_yes(call):
    uid = call.from_user.id
    if uid not in ad_builder_state:
        return
    ad_builder_state[uid]["step"] = "wait_channel"
    bot.edit_message_text(
        "أرسل يوزر القناة (مثال: @Eror_7):",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
    )


@bot.callback_query_handler(func=lambda call: call.data == "ad_has_channel_no")
def ad_ch_no(call):
    uid = call.from_user.id
    if uid not in ad_builder_state:
        return
    ad_builder_state[uid]["step"] = "wait_group_link"
    bot.edit_message_text(
        "<b>السؤال 3:</b> أرسل رابط المجموعة:",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data == "ad_media_photo")
def ad_mp(call):
    uid = call.from_user.id
    if uid not in ad_builder_state:
        return
    ad_builder_state[uid]["step"] = "wait_media"
    ad_builder_state[uid]["media_kind"] = "photo"
    bot.edit_message_text(
        "أرسل الصورة:",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
    )


@bot.callback_query_handler(func=lambda call: call.data == "ad_media_video")
def ad_mv(call):
    uid = call.from_user.id
    if uid not in ad_builder_state:
        return
    ad_builder_state[uid]["step"] = "wait_media"
    ad_builder_state[uid]["media_kind"] = "video"
    bot.edit_message_text(
        "أرسل الفيديو:",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
    )


@bot.message_handler(content_types=["photo", "video"])
def ad_media_handler(message):
    uid = message.from_user.id
    if uid in ad_builder_state and ad_builder_state[uid]["step"] == "wait_media":
        if message.content_type == "photo":
            ad_builder_state[uid]["media_file_id"] = message.photo[-1].file_id
            ad_builder_state[uid]["media_kind"] = "photo"
        elif message.content_type == "video":
            ad_builder_state[uid]["media_file_id"] = message.video.file_id
            ad_builder_state[uid]["media_kind"] = "video"
        ad_builder_state[uid]["step"] = "wait_blur"
        markup = InlineKeyboardMarkup(row_width=2).add(
            InlineKeyboardButton("تغويش", callback_data="ad_blur_yes"),
            InlineKeyboardButton("تخطي", callback_data="ad_blur_no"),
        )
        bot.send_message(
            message.chat.id,
            "<b>السؤال 7:</b> هل تريد تغويش الوسائط؟",
            reply_markup=markup,
            parse_mode="HTML",
        )
        return

    if message.content_type == "photo":
        handle_photo(message)


@bot.callback_query_handler(func=lambda call: call.data in ["ad_blur_yes", "ad_blur_no"])
def ad_blur(call):
    uid = call.from_user.id
    if uid not in ad_builder_state:
        return
    ad_builder_state[uid]["add_blur"] = call.data == "ad_blur_yes"
    ad_builder_state[uid]["step"] = "ready"
    finalize_ad(call.message, uid)


def finalize_ad(message, uid):
    data = ad_builder_state.get(uid)
    if not data:
        return
    prompt = (
        "Write a short Telegram ad (no emojis, no asterisks) based on: "
        f"Type: {data['group_type']}, Channel: {data['channel_username']}, "
        f"Link: {data['group_link']}, Owner: {data['user_id_handle']}, "
        f"Text: {data['custom_text']}. Put the invitation in <blockquote>."
    )
    try:
        res = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="qwen/qwen3.8-27b",
            max_tokens=400,
        )
        ad_text = res.choices[0].message.content.strip().replace("**", "").replace("*", "")
    except Exception:
        parts = [f"Type: {data['group_type']}"]
        if data.get("channel_username"):
            parts.append(f"Channel: {data['channel_username']}")
        if data.get("group_link"):
            parts.append(f"Link: {data['group_link']}")
        if data.get("user_id_handle"):
            parts.append(f"Owner: {data['user_id_handle']}")
        if data.get("custom_text"):
            parts.append(data["custom_text"])
        ad_text = "\n".join(parts)

    post_id = f"ad_{uid}_{int(time.time() * 1000)}"
    pending_posts[post_id] = {
        "type": "photo" if data.get("media_kind") == "photo" else ("video" if data.get("media_kind") == "video" else "text"),
        "file_id": data.get("media_file_id"),
        "caption": ad_text,
        "has_spoiler": data.get("add_blur", False),
        "channel": user_channels.get(str(uid)),
    }
    markup = InlineKeyboardMarkup().add(
        InlineKeyboardButton("تأكيد النشر", callback_data=f"ad_publish_final_{post_id}")
    )
    if data.get("media_file_id") and data.get("media_kind") == "video":
        bot.send_video(
            message.chat.id,
            data["media_file_id"],
            caption=ad_text,
            reply_markup=markup,
            parse_mode="HTML",
            has_spoiler=data.get("add_blur", False),
        )
    elif data.get("media_file_id") and data.get("media_kind") == "photo":
        bot.send_photo(
            message.chat.id,
            data["media_file_id"],
            caption=ad_text,
            reply_markup=markup,
            parse_mode="HTML",
            has_spoiler=data.get("add_blur", False),
        )
    else:
        bot.send_message(message.chat.id, ad_text, reply_markup=markup, parse_mode="HTML")


@bot.callback_query_handler(func=lambda call: call.data.startswith("ad_publish_final_"))
def ad_publish(call):
    post_id = call.data.replace("ad_publish_final_", "", 1)
    uid = call.from_user.id
    target_channel = user_channels.get(str(uid))
    if not target_channel:
        return bot.answer_callback_query(call.id, "⚠️ القناة غير مرتبطة.", show_alert=True)
    ad_data = pending_posts.get(post_id)
    if not ad_data:
        return bot.answer_callback_query(call.id, "انتهت صلاحية الإعلان", show_alert=True)
    try:
        if ad_data["type"] == "video" and ad_data.get("file_id"):
            bot.send_video(
                target_channel,
                ad_data["file_id"],
                caption=ad_data["caption"],
                parse_mode="HTML",
                has_spoiler=ad_data.get("has_spoiler", False),
            )
        elif ad_data["type"] == "photo" and ad_data.get("file_id"):
            bot.send_photo(
                target_channel,
                ad_data["file_id"],
                caption=ad_data["caption"],
                parse_mode="HTML",
                has_spoiler=ad_data.get("has_spoiler", False),
            )
        else:
            bot.send_message(target_channel, ad_data["caption"], parse_mode="HTML")
        stats["published_count"] += 1
        save_json(STATS_FILE, stats)
        pending_posts.pop(post_id, None)
        ad_builder_state.pop(uid, None)
        bot.answer_callback_query(call.id, "✅ تم النشر بنجاح.", show_alert=True)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "<b>مرحباً بك في لوحة التحكم</b>",
            reply_markup=get_main_panel(uid),
            parse_mode="HTML",
        )
    except Exception as e:
        bot.answer_callback_query(call.id, f"خطأ أثناء النشر: {e}", show_alert=True)


def handle_photo(message):
    uid = message.from_user.id
    if uid in audio_edit_state and audio_edit_state[uid]["step"] == "waiting_for_cover":
        audio_edit_state[uid]["cover_data"] = bot.download_file(
            bot.get_file(message.photo[-1].file_id).file_path
        )
        audio_edit_state[uid]["step"] = "waiting_for_audio"
        bot.send_message(
            message.chat.id,
            "<b>الخطوة 2:</b> أرسل ملف الصوت (MP3):",
            parse_mode="HTML",
        )
        return

    if uid != ADMIN_ID and str(uid) not in user_channels:
        return bot.send_message(
            message.chat.id,
            "⛔ عذراً، يجب عليك التحقق من رفع البوت أولاً.",
            reply_markup=InlineKeyboardMarkup().add(
                InlineKeyboardButton("التحقق", callback_data="verify_channel")
            ),
        )

    settings = user_settings.get(uid, get_default_settings())
    if settings["status"] == "OFF":
        return bot.send_message(message.chat.id, "معطل.", reply_markup=get_main_panel(uid))

    msg_loading = bot.send_message(message.chat.id, "جاري التحليل...")
    try:
        base64_image = base64.b64encode(
            bot.download_file(bot.get_file(message.photo[-1].file_id).file_path)
        ).decode("utf-8")
        prompt = build_prompt_instruction(settings["category"], settings["language"], mode="short")
        res = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}},
                    ],
                }
            ],
            model="qwen/qwen3.8-27b",
            max_tokens=500,
        )
        ai_text = res.choices[0].message.content.strip().replace("*", "")
        final_caption = (
            f"<b>{ai_text}</b>\n\n{settings['hashtags']}"
            if settings["add_hashtags"]
            else f"<b>{ai_text}</b>"
        )
        post_id = f"img_{int(time.time() * 1000)}"
        target_channel = user_channels.get(str(uid))
        pending_posts[post_id] = {
            "type": "photo",
            "file_id": message.photo[-1].file_id,
            "caption": final_caption,
            "channel": target_channel,
        }
        saved_images[post_id] = {
            "photo_id": message.photo[-1].file_id,
            "user_id": uid,
            "settings": dict(settings),
            "channel": target_channel,
        }
        markup = InlineKeyboardMarkup(row_width=2).add(
            InlineKeyboardButton("نشر الآن", callback_data=f"confirm_{post_id}"),
            InlineKeyboardButton("جدولة", callback_data=f"schedule_{post_id}"),
            InlineKeyboardButton("تغيير العبارة", callback_data=f"regen_image_{post_id}"),
            InlineKeyboardButton("إضافة ملف صوتي", callback_data=f"add_audio_to_post_{post_id}"),
            InlineKeyboardButton("إلغاء", callback_data=f"cancel_{post_id}"),
        )
        try:
            bot.delete_message(message.chat.id, msg_loading.message_id)
        except Exception:
            pass
        bot.send_photo(
            message.chat.id,
            photo=message.photo[-1].file_id,
            caption=f"<b>معاينة:</b>\n\n{final_caption}",
            reply_markup=markup,
            parse_mode="HTML",
        )
    except Exception as e:
        try:
            bot.delete_message(message.chat.id, msg_loading.message_id)
        except Exception:
            pass
        bot.send_message(message.chat.id, f"خطأ: {e}", reply_markup=get_main_panel(uid))


@bot.message_handler(content_types=["audio", "document"])
def handle_audio_merge(message):
    uid = message.from_user.id
    file_id = None
    if message.content_type == "audio":
        file_id = message.audio.file_id
    elif message.content_type == "document" and message.document.mime_type == "audio/mpeg":
        file_id = message.document.file_id

    if uid in pending_audio_merge:
        if not file_id:
            return bot.reply_to(message, "❌ يرجى إرسال ملف بصيغة MP3.")
        merge_info = pending_audio_merge.pop(uid)
        try:
            audio_data = bot.download_file(bot.get_file(file_id).file_path)
            cover_bytes = None
            if merge_info.get("photo_id"):
                cover_bytes = bot.download_file(bot.get_file(merge_info["photo_id"]).file_path)
                rebuilt_audio, thumb_jpg = rebuild_audio_with_cover(audio_data, cover_bytes)
            else:
                rebuilt_audio, thumb_jpg = audio_data, None

            audio_post_id = f"aud_{int(time.time() * 1000)}"
            pending_posts[audio_post_id] = {
                "type": "audio_post",
                "audio_b64": base64.b64encode(rebuilt_audio).decode("utf-8"),
                "thumb_b64": base64.b64encode(thumb_jpg).decode("utf-8") if thumb_jpg else None,
                "caption": merge_info["caption"],
                "channel": merge_info["channel"],
            }
            buf = io.BytesIO(rebuilt_audio)
            buf.name = "track.mp3"
            markup = InlineKeyboardMarkup().add(
                InlineKeyboardButton("نشر في القناة الآن", callback_data=f"confirm_{audio_post_id}"),
                InlineKeyboardButton("إلغاء", callback_data=f"cancel_{audio_post_id}"),
            )
            bot.send_audio(
                message.chat.id,
                buf,
                caption=f"<b>معاينة المقطع الصوتي:</b>\n\n{merge_info['caption']}",
                title=CHANNEL_NAME,
                performer="@Eror_7",
                thumb=thumb_jpg,
                reply_markup=markup,
                parse_mode="HTML",
            )
        except Exception as e:
            bot.send_message(message.chat.id, f"❌ خطأ أثناء تجهيز الصوت: {e}")
        return

    if uid in audio_edit_state and audio_edit_state[uid]["step"] == "waiting_for_audio":
        if not file_id:
            return bot.reply_to(message, "❌ يرجى إرسال ملف بصيغة MP3.")
        try:
            audio_data = bot.download_file(bot.get_file(file_id).file_path)
            rebuilt, cover_jpg = rebuild_audio_with_cover(audio_data, audio_edit_state[uid]["cover_data"])
            audio_buffer = io.BytesIO(rebuilt)
            audio_buffer.name = "red_world_audio.mp3"
            audio_edit_state[uid]["rebuilt_b64"] = base64.b64encode(rebuilt).decode("utf-8")
            audio_edit_state[uid]["thumb_b64"] = base64.b64encode(cover_jpg).decode("utf-8")
            markup = InlineKeyboardMarkup().add(
                InlineKeyboardButton(f"{CHANNEL_NAME}", url=CHANNEL_LINK),
                InlineKeyboardButton("نشر في القناة", callback_data=f"publish_standalone_audio_{uid}"),
            )
            bot.send_audio(
                message.chat.id,
                audio_buffer,
                title=CHANNEL_NAME,
                performer="@Eror_7",
                thumb=cover_jpg,
            )
            bot.send_message(message.chat.id, "تم إضافة الحقوق بنجاح.", reply_markup=markup)
        except Exception as e:
            bot.send_message(message.chat.id, f"❌ خطأ: {e}")


@bot.callback_query_handler(func=lambda call: call.data.startswith("publish_standalone_audio_"))
def publish_standalone_audio(call):
    uid = int(call.data.split("_")[3])
    target_channel = user_channels.get(str(uid))
    if not target_channel:
        return bot.answer_callback_query(call.id, "⚠️ القناة غير مرتبطة.", show_alert=True)
    state = audio_edit_state.get(uid)
    if not state or not state.get("rebuilt_b64"):
        return bot.answer_callback_query(call.id, "⚠️ لا يوجد ملف صوتي جاهز للنشر.", show_alert=True)
    try:
        audio_buf = io.BytesIO(base64.b64decode(state["rebuilt_b64"]))
        audio_buf.name = "red_world_audio.mp3"
        thumb_bytes = base64.b64decode(state["thumb_b64"]) if state.get("thumb_b64") else None
        bot.send_audio(
            target_channel,
            audio_buf,
            title=CHANNEL_NAME,
            performer="@Eror_7",
            thumb=thumb_bytes,
        )
        stats["published_count"] += 1
        save_json(STATS_FILE, stats)
        audio_edit_state.pop(uid, None)
        bot.answer_callback_query(call.id, "✅ تم النشر بنجاح!", show_alert=True)
        bot.send_message(
            call.message.chat.id,
            "<b>مرحباً بك في لوحة التحكم</b>",
            reply_markup=get_main_panel(uid),
            parse_mode="HTML",
        )
    except Exception as e:
        bot.answer_callback_query(call.id, f"❌ خطأ: {e}", show_alert=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith("add_audio_to_post_"))
def add_audio_to_post(call):
    post_id = call.data.replace("add_audio_to_post_", "", 1)
    if post_id not in pending_posts:
        return bot.answer_callback_query(call.id, "انتهت الصلاحية", show_alert=True)
    pending_audio_merge[call.from_user.id] = {
        "post_id": post_id,
        "photo_id": pending_posts[post_id].get("file_id"),
        "caption": pending_posts[post_id].get("caption", ""),
        "channel": pending_posts[post_id].get("channel"),
    }
    bot.send_message(
        call.message.chat.id,
        "<b>⟨ إضافة ملف صوتي ⟩</b>\n\nأرسل ملف الصوت (MP3) الآن:",
        parse_mode="HTML",
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("schedule_"))
def schedule(call):
    post_id = call.data.split("_", 1)[1]
    if post_id not in pending_posts:
        return bot.answer_callback_query(call.id, "انتهت الصلاحية", show_alert=True)
    schedule_wait_state[call.from_user.id] = post_id
    bot.send_message(call.message.chat.id, "⏳ أرسل عدد الدقائق للتأجيل (مثال: 30):")
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "leave_channel")
def leave_channel(call):
    if str(call.from_user.id) in user_channels:
        del user_channels[str(call.from_user.id)]
        save_json(DB_FILE, user_channels)
        bot.answer_callback_query(call.id, text="✅ تم إلغاء الارتباط.", show_alert=True)
        send_welcome(call.message)
    else:
        bot.answer_callback_query(call.id, "⚠️ لا توجد قناة مرتبطة.", show_alert=True)


@bot.callback_query_handler(func=lambda call: call.data == "show_stats")
def show_stats(call):
    cid = user_channels.get(str(call.from_user.id))
    if not cid:
        return bot.answer_callback_query(call.id, "⚠️ القناة غير مرتبطة.", show_alert=True)
    try:
        chat_obj = bot.get_chat(cid)
        members_count = bot.get_chat_member_count(cid)
        text = (
            "<b>⟨ التقرير ⟩</b>\n\n"
            f"<blockquote><b>القناة:</b> {chat_obj.title}\n"
            f"<b>المشتركين:</b> {members_count}\n"
            f"<b>المنشورات:</b> {stats['published_count']}</blockquote>"
        )
        bot.edit_message_text(
            text,
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=InlineKeyboardMarkup().add(
                InlineKeyboardButton("رجوع", callback_data="main_menu")
            ),
            parse_mode="HTML",
        )
    except Exception as e:
        bot.answer_callback_query(call.id, f"خطأ: {e}", show_alert=True)


@bot.callback_query_handler(func=lambda call: call.data == "show_source")
def show_source(call):
    try:
        dev_name = bot.get_chat(ADMIN_ID).first_name
    except Exception:
        dev_name = "المطور"
    text = (
        "<b>⟨ RED WORLD ⟩</b>\n\n"
        f"<blockquote><b>المطور:</b> {dev_name}\n"
        f"<b>البوت:</b> @{BOT_USERNAME}</blockquote>"
    )
    markup = InlineKeyboardMarkup(row_width=2).add(
        InlineKeyboardButton(f"المطور: {dev_name}", url=f"tg://user?id={ADMIN_ID}"),
        InlineKeyboardButton("رجوع", callback_data="main_menu"),
    )
    bot.edit_message_text(
        text,
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=markup,
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("confirm_"))
def confirm_post(call):
    post_id = call.data.split("_", 1)[1]
    if post_id not in pending_posts:
        return bot.answer_callback_query(call.id, "انتهت الصلاحية")
    data = pending_posts[post_id]
    try:
        execute_publish(data)
        pending_posts.pop(post_id, None)
        bot.answer_callback_query(call.id, text="تم النشر")
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "<b>مرحباً بك في لوحة التحكم</b>",
            reply_markup=get_main_panel(call.from_user.id),
            parse_mode="HTML",
        )
    except Exception as e:
        bot.answer_callback_query(call.id, f"خطأ: {e}")


@bot.callback_query_handler(func=lambda call: call.data.startswith("cancel_"))
def cancel_post(call):
    post_id = call.data.split("_", 1)[1]
    pending_posts.pop(post_id, None)
    try:
        bot.delete_message(call.message.chat.id, call.message.message_id)
    except Exception:
        pass
    bot.send_message(
        call.message.chat.id,
        "<b>مرحباً بك في لوحة التحكم</b>",
        reply_markup=get_main_panel(call.from_user.id),
        parse_mode="HTML",
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("regen_image_"))
def regen_image(call):
    post_id = call.data.replace("regen_image_", "", 1)
    if post_id not in saved_images:
        return bot.answer_callback_query(call.id, "انتهت الصلاحية", show_alert=True)
    data = saved_images[post_id]
    try:
        base64_image = base64.b64encode(
            bot.download_file(bot.get_file(data["photo_id"]).file_path)
        ).decode("utf-8")
        prompt = build_prompt_instruction(
            data["settings"]["category"], data["settings"]["language"], mode="short"
        )
        res = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}},
                    ],
                }
            ],
            model="qwen/qwen3.8-27b",
            max_tokens=500,
        )
        ai_text = res.choices[0].message.content.strip().replace("*", "")
        final_caption = (
            f"<b>{ai_text}</b>\n\n{data['settings']['hashtags']}"
            if data["settings"]["add_hashtags"]
            else f"<b>{ai_text}</b>"
        )
        new_post_id = f"img_{int(time.time() * 1000)}"
        pending_posts[new_post_id] = {
            "type": "photo",
            "file_id": data["photo_id"],
            "caption": final_caption,
            "channel": data["channel"],
        }
        saved_images[new_post_id] = data
        markup = InlineKeyboardMarkup(row_width=2).add(
            InlineKeyboardButton("نشر الآن", callback_data=f"confirm_{new_post_id}"),
            InlineKeyboardButton("جدولة", callback_data=f"schedule_{new_post_id}"),
            InlineKeyboardButton("تغيير العبارة", callback_data=f"regen_image_{new_post_id}"),
            InlineKeyboardButton("إضافة ملف صوتي", callback_data=f"add_audio_to_post_{new_post_id}"),
            InlineKeyboardButton("إلغاء", callback_data=f"cancel_{new_post_id}"),
        )
        bot.send_photo(
            call.message.chat.id,
            photo=data["photo_id"],
            caption=f"<b>معاينة جديدة:</b>\n\n{final_caption}",
            reply_markup=markup,
            parse_mode="HTML",
        )
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
    except Exception as e:
        bot.send_message(call.message.chat.id, f"خطأ: {e}")


@bot.message_handler(content_types=["text"])
def handle_text(message):
    if not message.text or message.text.startswith("/"):
        return
    uid = message.from_user.id

    if uid in schedule_wait_state:
        post_id = schedule_wait_state.pop(uid)
        if post_id not in pending_posts:
            return bot.send_message(message.chat.id, "⚠️ انتهت صلاحية المنشور.")
        try:
            minutes = int(message.text.strip())
            if minutes <= 0:
                raise ValueError
        except ValueError:
            return bot.send_message(message.chat.id, "❌ يرجى إرسال رقم صحيح أكبر من صفر.")

        target_channel = user_channels.get(str(uid)) or pending_posts[post_id].get("channel")
        if not target_channel:
            return bot.send_message(message.chat.id, "⚠️ القناة غير مرتبطة.")

        sched_id = f"sch_{int(time.time() * 1000)}"
        post_item = dict(pending_posts.pop(post_id))
        post_item["channel"] = target_channel
        post_item["notify_chat_id"] = message.chat.id
        post_item["run_at"] = time.time() + (minutes * 60)

        scheduled_posts[sched_id] = post_item
        save_json(SCHEDULE_FILE, scheduled_posts)

        timer = threading.Timer(minutes * 60, run_scheduled_post, args=(sched_id,))
        timer.daemon = True
        timer.start()
        scheduled_timers[sched_id] = timer

        bot.send_message(
            message.chat.id,
            f"✅ تمت جدولة النشر بعد {minutes} دقيقة.",
            reply_markup=get_main_panel(uid),
        )
        return

    if uid in ad_builder_state:
        state = ad_builder_state[uid]
        step = state.get("step")
        if step == "wait_channel":
            state["channel_username"] = message.text.strip()
            state["step"] = "wait_group_link"
            bot.send_message(message.chat.id, "<b>السؤال 3:</b> أرسل رابط المجموعة:", parse_mode="HTML")
            return
        if step == "wait_group_link":
            state["group_link"] = message.text.strip()
            state["step"] = "wait_owner"
            bot.send_message(message.chat.id, "<b>السؤال 4:</b> أرسل معرف حسابك:", parse_mode="HTML")
            return
        if step == "wait_owner":
            state["user_id_handle"] = message.text.strip()
            state["step"] = "wait_custom_text"
            bot.send_message(message.chat.id, "<b>السؤال 5:</b> أرسل رسالة ترويجية:", parse_mode="HTML")
            return
        if step == "wait_custom_text":
            state["custom_text"] = message.text.strip()
            state["step"] = "choose_media"
            markup = InlineKeyboardMarkup(row_width=2).add(
                InlineKeyboardButton("صورة", callback_data="ad_media_photo"),
                InlineKeyboardButton("فيديو", callback_data="ad_media_video"),
            )
            bot.send_message(
                message.chat.id,
                "<b>السؤال 6:</b> صورة أم فيديو؟",
                reply_markup=markup,
                parse_mode="HTML",
            )
            return

    if uid != ADMIN_ID and str(uid) not in user_channels:
        return bot.send_message(message.chat.id, "⛔ عذراً، يجب التحقق أولاً.")

    settings = user_settings.get(uid, get_default_settings())
    if settings["text_only_mode"] and settings["status"] == "ON":
        try:
            bot.delete_message(message.chat.id, message.message_id)
        except Exception:
            pass
        try:
            prompt = build_prompt_instruction(settings["category"], settings["language"], mode="short")
            res = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="qwen/qwen3.8-27b",
                max_tokens=500,
            )
            ai_text = res.choices[0].message.content.strip().replace("*", "")
            final_caption = (
                f"<b>{ai_text}</b>\n\n{settings['hashtags']}"
                if settings["add_hashtags"]
                else f"<b>{ai_text}</b>"
            )
            post_id = f"txt_{int(time.time() * 1000)}"
            pending_posts[post_id] = {
                "type": "text",
                "caption": final_caption,
                "channel": user_channels.get(str(uid)),
            }
            markup = InlineKeyboardMarkup(row_width=3).add(
                InlineKeyboardButton("نشر الآن", callback_data=f"confirm_{post_id}"),
                InlineKeyboardButton("جدولة", callback_data=f"schedule_{post_id}"),
                InlineKeyboardButton("إلغاء", callback_data=f"cancel_{post_id}"),
            )
            bot.send_message(
                message.chat.id,
                f"<b>معاينة:</b>\n\n{final_caption}",
                reply_markup=markup,
                parse_mode="HTML",
            )
        except Exception:
            pass


@bot.callback_query_handler(func=lambda call: call.data == "start_audio_edit")
def start_audio_edit(call):
    audio_edit_state[call.from_user.id] = {"step": "waiting_for_cover"}
    bot.edit_message_text(
        "<b>⟨ حقوق النشر الصوتي ⟩</b>\n\nالخطوة 1: أرسل الصورة (Cover):",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        parse_mode="HTML",
    )


restore_schedules_on_startup()
print("Bot is running...")
bot.infinity_polling()
