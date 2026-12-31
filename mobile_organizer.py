import json
import os
import sys
import time
import shutil
import copy
import shlex
import csv
import io
import base64
import calendar
import re
import urllib.request
import urllib.error
import subprocess
import threading
from datetime import datetime, timedelta

CURRENT_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_SCRIPT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_SCRIPT_DIR)

try:
    import repair_and_health as doctor  # type: ignore
    HAS_DOCTOR = True
except ImportError:
    HAS_DOCTOR = False

try:
    import context_engine as nlp  # type: ignore
    HAS_NLP = True
except ImportError:
    HAS_NLP = False

# Безопасная папка данных внутри памяти приложения Android / Termux
APP_DIR = os.path.join(os.path.expanduser("~"), "MyOrganizer_Mobile")
if not os.path.exists(APP_DIR):
    os.makedirs(APP_DIR)

DB_FILE = os.path.join(APP_DIR, "mobile_data.json")
CONFIG_FILE = os.path.join(APP_DIR, "mobile_config.json")
STATS_FILE = os.path.join(APP_DIR, "mobile_stats.json")
ARCHIVE_FILE = os.path.join(APP_DIR, "mobile_archive.json")
ALIASES_FILE = os.path.join(APP_DIR, "mobile_aliases.json")
TEMPLATES_FILE = os.path.join(APP_DIR, "mobile_templates.json")
BACKUP_DIR = os.path.join(APP_DIR, "mobile_backups")

if not os.path.exists(BACKUP_DIR):
    os.makedirs(BACKUP_DIR)

SYNC_PORT = 8765
DEFAULT_DATA = {
    "__type__": "folder",
    "__content__": {
        "дела": {
            "__type__": "folder",
            "__content__": {
                "важные дела": {"__type__": "folder", "__content__": {}},
                "не важные дела": {"__type__": "folder", "__content__": {}}
            }
        },
        "заметки": {"__type__": "folder", "__content__": {}},
        "дневник": {"__type__": "folder", "__content__": {}}
    }
}

DEFAULT_ALIASES = {
    "\\п": "\\план на день",
    "\\сз": "\\создать задачу",
    "\\с": "\\статистика",
    "\\р": "\\расписание",
    "\\а": "\\архив",
    "\\к": "\\календарь",
    "\\т": "\\туннель"
}

DEFAULT_STATS = {
    "tasks_created": 0,
    "tasks_resolved": 0,
    "task_durations": [],
    "in_progress_durations": [],
    "deadline_durations": [],
    "notes_created": 0,
    "checks_created": 0,
    "checks_completed": 0,
    "inboxes_created": 0,
    "links_created": 0,
    "files_created": 0,
    "files_deleted": 0,
    "focus_sessions": 0,
    "focus_durations": [],
    "moves_count": 0,
    "teleports_count": 0,
    "teleport_targets": {},
    "searches_count": 0,
    "search_queries": {},
    "backups_saved": 0,
    "backups_run": 0,
    "backup_slots_usage": {},
    "trees_viewed": 0,
    "tree_targets_usage": {},
    "hourly_activity": {str(h): 0 for h in range(24)},
    "weekday_activity": {str(d): 0 for d in range(7)},
    "habit_history": {},
    "deadline_postpones": {},
    "distraction_seconds": 0
}
LOCALIZATION = {
    "ru": {
        "main_menu": "Главное меню (Моб.)",
        "empty_folder": "[Раздел пуст]",
        "folders_title": "Папки:",
        "tasks_in_progress": "Задачи В ПРОЦЕССЕ (Самый высокий приоритет):",
        "tasks_title": "Остальные задачи (сортировка по важности):",
        "notes_title": "Заметки и конспекты:",
        "importance_label": "Важность",
        "description_label": "Описание",
        "deadline_label": "До дедлайна",
        "status_label": "Статус",
        "welcome": "Органайзер Mobile. Наберите \\команды или \\гайд.",
        "current_location": "Вы находитесь в:",
        "input_prompt": "Введите команду или имя: ",
        "go_back_msg": "⬅️ Возвращаемся назад...",
        "exit_msg": "👋 Выход из мобильного органайзера.",
        "err_unknown": "❌ Неизвестная команда. Напишите \\команды для справки.",
        "err_empty_name": "❌ Ошибка: Имя или текст не могут быть пустыми.",
        "err_back_name": "❌ Ошибка: Нельзя назвать объект словом 'обратно' или 'back'.",
        "err_duplicate": "❌ Ошибка: Название уже занято другим объектом.",
        "err_not_found": "❌ Ошибка: Объект не найден в системе.",
        "err_importance_int": "❌ Ошибка: Важность должна быть целым числом.",
        "err_task_args": "❌ Ошибка: Неверный формат команды.",
        "err_deadline_format": "❌ Ошибка: Формат даты должен быть ЧЧ.ММ ДД.ММ.ГГ",
        "warn_exists": "⚠️ Объект с таким названием уже существует.",
        "prompt_suffix": "Добавить числовой суффикс к названию? (y/n): ",
        "success_folder": "✅ Папка успешно создана!",
        "success_task": "✅ Задача успешно создана!",
        "success_note": "📝 Заметка успешно создана!",
        "success_delete": "🗑️ Объект успешно удален.",
        "success_resolved": "🎉 Задача решена и перенесена в Архив!",
        "success_rename": "🔄 Объект переименован!",
        "success_move": "📦 Объект успешно перенесен!",
        "success_importance": "🔺 Важность задачи успешно изменена!",
        "success_description": "📝 Описание задачи успешно обновлено!",
        "success_append": "➕ Текст успешно дописан в заметку!",
        "success_link": "🔗 Заметка успешно привязана к задаче!",
        "success_inbox": "📥 Мысль сохранена в Инбокс!",
        "lang_switched": "Language switched to English!",
        "search_title": "🔍 Результаты поиска по запросу",
        "search_empty": "Ничего не найдено.",
        "search_found_in": "Найдено в",
        "help_title": "\n📜 СПИСОК МОБИЛЬНЫХ КОМАНД:",
        "overdue": "🛑 ПРОСРОЧЕНО!",
        "task_list_scope": "Сводный список задач для",
        "no_tasks": "[Задач нет]",
        "tree_title": "Структурное дерево",
        "current_version": "Текущая мобильная версия",
        "backup_version_title": "Сохранение бэкапа",
        "err_backup_slots": "❌ Номер слота должен быть от 1 до 10.",
        "err_backup_format": "❌ \\сохранить [номер слота]",
        "err_run_format": "❌ \\запустить [номер слота]",
        "backup_saved_ok": "💾 Успешно сохранено в ячейку бэкапа",
        "backup_activated": "🔄 Бэкап запущен! Прошлая версия перемещена в ячейку",
        "err_in_progress_delete": "❌ Ошибка: Нельзя удалить задачу в процессе!",
        "err_move_format": "❌ \\перенести \"имя\" в \"папка\"",
        "err_deadline_args": "❌ Ошибка формата дедлайна",
        "timer_started": "⏳ Таймер фокуса запущен на",
        "timer_dont_disturb": "Не отвлекайся!",
        "timer_left": "Осталось",
        "timer_done": "\n🎉 Время вышло! Отличная работа!",
        "timer_stopped": "\n⏹️ Таймер остановлен.",
        "timer_err_number": "❌ Ошибка: Укажите корректное число времени.",
        "status_created": "создано",
        "status_in_progress": "в процессе",
        "stats_path_msg": f"📁 Мобильная папка данных: {APP_DIR}",
        "undo_ok": "↩️ Последнее изменение успешно отменено!",
        "undo_empty": "⚠️ Нечего отменять (история изменений пуста).",
        "dep_blocked": "🔒 Ошибка: Задача заблокирована! Сначала решите:",
        "dep_ok": "⛓️ Зависимость успешно установлена!",
        "repeat_ok": "🔁 Для задачи настроено повторение (дней):",
        "repeat_recreated": "🔁 Регулярная задача пересоздана на новый срок:",
        "today_title": "📅 ПЛАН НА СЕГОДНЯ (В процессе + ближайшие 48 часов):",
        "est_ok": "⏱️ Оценка трудозатрат установлена (минут):",
        "encrypt_ok": "🔐 Объект успешно зашифрован паролем!",
        "decrypt_ok": "🔓 Объект успешно расшифрован!",
        "wrong_pass": "❌ Неверный пароль! Доступ запрещён.",
        "already_enc": "⚠️ Этот объект уже зашифрован.",
        "not_enc": "⚠️ Этот объект не зашифрован.",
        "template_ok": "🏗️ Шаблон проекта развёрнут!",
        "alias_ok": "⚡ Быстрое сокращение сохранено!",
        "archive_empty": "🗄️ Архив закрытых задач пока пуст.",
        "restore_ok": "♻️ Задача восстановлена из архива!"
    },
    "en": {
        "main_menu": "Main menu (Mobile)",
        "empty_folder": "[Folder is empty]",
        "folders_title": "Folders:",
        "tasks_in_progress": "Tasks IN PROGRESS (Highest priority):",
        "tasks_title": "Other tasks (sorted by importance):",
        "notes_title": "Notes & Articles:",
        "importance_label": "Importance",
        "description_label": "Description",
        "deadline_label": "Time left",
        "status_label": "Status",
        "welcome": "Organizer Mobile. Type \\commands or \\guide.",
        "current_location": "You are in:",
        "input_prompt": "Enter command or name: ",
        "go_back_msg": "⬅️ Going back...",
        "exit_msg": "👋 Exiting mobile organizer.",
        "err_unknown": "❌ Unknown command. Type \\commands for help.",
        "err_empty_name": "❌ Error: Name or text cannot be empty.",
        "err_back_name": "❌ Error: Cannot name an object 'обратно' or 'back'.",
        "err_duplicate": "❌ Error: Name is already taken.",
        "err_not_found": "❌ Error: Object not found.",
        "err_importance_int": "❌ Error: Importance must be an integer.",
        "err_task_args": "❌ Error: Invalid command format.",
        "err_deadline_format": "❌ Error: Date format must be HH.MM DD.MM.YY",
        "warn_exists": "⚠️ An object with this name already exists.",
        "prompt_suffix": "Add a numeric suffix to the name? (y/n): ",
        "success_folder": "✅ Folder created successfully!",
        "success_task": "✅ Task created successfully!",
        "success_note": "📝 Note created successfully!",
        "success_delete": "🗑️ Object deleted successfully.",
        "success_resolved": "🎉 Task resolved and moved to Archive!",
        "success_rename": "🔄 Object renamed successfully!",
        "success_move": "📦 Object moved successfully!",
        "success_importance": "🔺 Task importance updated successfully!",
        "success_description": "📝 Task description updated successfully!",
        "success_append": "➕ Text appended to note successfully!",
        "success_link": "🔗 Note successfully linked to task!",
        "success_inbox": "📥 Thought saved to Inbox!",
        "lang_switched": "Язык переключен на русский!",
        "search_title": "🔍 Search results for query",
        "search_empty": "Nothing found.",
        "search_found_in": "Found in",
        "help_title": "\n📜 MOBILE COMMANDS LIST:",
        "overdue": "🛑 OVERDUE!",
        "task_list_scope": "Summary task list for",
        "no_tasks": "[No tasks found]",
        "tree_title": "Structure tree",
        "current_version": "Current mobile version",
        "backup_version_title": "Backup Save",
        "err_backup_slots": "❌ Slot number must be between 1 and 10.",
        "err_backup_format": "❌ \\save [slot number]",
        "err_run_format": "❌ \\run [slot number]",
        "backup_saved_ok": "💾 Successfully saved to backup slot",
        "backup_activated": "🔄 Backup activated! Previous version moved to slot",
        "err_in_progress_delete": "❌ Error: Cannot delete a task in progress!",
        "err_move_format": "❌ \\move \"name\" to \"folder\"",
        "err_deadline_args": "❌ Invalid deadline format",
        "timer_started": "⏳ Focus timer started for",
        "timer_dont_disturb": "Stay focused!",
        "timer_left": "Time left",
        "timer_done": "\n🎉 Time is up! Great job!",
        "timer_stopped": "\n⏹️ Timer stopped.",
        "timer_err_number": "❌ Error: Please specify a correct number for time.",
        "status_created": "created",
        "status_in_progress": "in progress",
        "stats_path_msg": f"📁 Mobile data folder: {APP_DIR}",
        "undo_ok": "↩️ Last action successfully undone!",
        "undo_empty": "⚠️ Nothing to undo (history is empty).",
        "dep_blocked": "🔒 Error: Task is blocked! Complete this first:",
        "dep_ok": "⛓️ Dependency successfully set!",
        "repeat_ok": "🔁 Task repeat interval set (days):",
        "repeat_recreated": "🔁 Recurring task recreated for next date:",
        "today_title": "📅 SMART PLAN FOR TODAY (In progress + next 48 hours):",
        "est_ok": "⏱️ Time estimate set (minutes):",
        "encrypt_ok": "🔐 Object encrypted with password!",
        "decrypt_ok": "🔓 Object decrypted successfully!",
        "wrong_pass": "❌ Incorrect password! Access denied.",
        "already_enc": "⚠️ This object is already encrypted.",
        "not_enc": "⚠️ This object is not encrypted.",
        "template_ok": "🏗️ Project template deployed!",
        "alias_ok": "⚡ Command alias saved!",
        "archive_empty": "🗄️ Closed tasks archive is currently empty.",
        "restore_ok": "♻️ Task restored from archive!"
    }
}

config = {"lang": "ru", "server_ip": "192.168.1.100", "cmd_prefix": "\\", "device_id": "", "rolling_token": ""}
SEARCH_TELEPORT_CACHE = {}
UNDO_STACK = []
CURRENT_INDEX_MAP = {}
def t(key):
    return LOCALIZATION[config["lang"]].get(key, key)

def record_undo(data_tree):
    UNDO_STACK.append(copy.deepcopy(data_tree))
    if len(UNDO_STACK) > 20:
        UNDO_STACK.pop(0)

def log_object_command(obj_item, cmd_str):
    if "command_history" not in obj_item:
        old_raw = obj_item.get("raw_command")
        obj_item["command_history"] = [old_raw] if old_raw else []
    obj_item["command_history"].append(cmd_str)

def load_json_file(path, default_val):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return copy.deepcopy(default_val)
    return copy.deepcopy(default_val)

def save_json_file(path, obj):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=4)
    except Exception:
        pass

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                for k in config:
                    if k in loaded: config[k] = loaded[k]
        except Exception:
            pass

def save_config():
    save_json_file(CONFIG_FILE, config)

def pair_with_pc(dev_name, pin_code):
    """Привязывает телефон к серверу ноутбука по одноразовому PIN-коду."""
    url = f"http://{config['server_ip']}:{SYNC_PORT}/pair"
    payload = json.dumps({"name": dev_name, "pin": pin_code}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                res = json.loads(resp.read().decode("utf-8"))
                config["device_id"] = res["device_id"]
                config["rolling_token"] = res["token"]
                save_config()
                print(f"✅ Телефон успешно привязан к ноутбуку! ID устройства: {res['device_id']}")
    except Exception:
        print("❌ Сервер отклонил привязку (неверный PIN, превышен лимит устройств или нет связи).")

def get_auth_headers(extra=None):
    headers = {
        "X-Device-ID": config.get("device_id", ""),
        "X-Rolling-Token": config.get("rolling_token", "")
    }
    if extra: headers.update(extra)
    return headers

def save_next_token(resp):
    next_tok = resp.headers.get("X-Next-Token")
    if next_tok:
        config["rolling_token"] = next_tok
        save_config()

def push_to_pc(data_tree, stats_obj, archive_list):
    url = f"http://{config['server_ip']}:{SYNC_PORT}/push"
    bundle = {"data": data_tree, "stats": stats_obj, "archive": archive_list, "pushed_at": datetime.now().strftime("%H:%M:%S %d.%m.%Y")}
    payload = json.dumps(bundle, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers=get_auth_headers({"Content-Type": "application/json; charset=utf-8"}), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                save_next_token(resp)
                print(f"📤 Отправлено на ноутбук ({config['server_ip']})! Динамический ключ обновлён.")
    except Exception:
        print(f"❌ Ошибка связи или доступа (проверьте Wi-Fi и привязку устройства).")

def pull_from_pc(current_data):
    url = f"http://{config['server_ip']}:{SYNC_PORT}/pull"
    req = urllib.request.Request(url, headers=get_auth_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                save_next_token(resp)
                new_data = json.loads(resp.read().decode("utf-8"))
                if "__type__" in new_data and "__content__" in new_data:
                    save_json_file(os.path.join(BACKUP_DIR, "backup_10.json"), current_data)
                    print("📥 Свежая база скачана! Ключ обновлён (старая база в слоте #10).")
                    return new_data
    except Exception:
        print(f"❌ Ошибка скачивания или доступа (проверьте Wi-Fi и привязку устройства).")
    return None

def update_code_ota():
    """Запускает внешний updater.py и завершает текущий процесс, чтобы файлы перезаписались навсегда."""
    updater_path = os.path.join(CURRENT_SCRIPT_DIR, "updater.py")
    if not os.path.exists(updater_path):
        print("❌ Файл updater.py не найден рядом с mobile_organizer.py!")
        return
    print("🚀 Запуск внешнего установщика обновлений (updater.py)...")
    subprocess.Popen([sys.executable, updater_path])
    sys.exit(0)

def send_ping_to_pc(silent=False):
    """Отправляет сигнал проверки связи на сервер ПК и обновляет динамический ключ."""
    if not config.get("device_id") or not config.get("rolling_token"):
        if not silent:
            print("⚠️ Телефон ещё не привязан к ПК (используйте \\привязать).")
        return False

    url = f"http://{config['server_ip']}:{SYNC_PORT}/ping"
    req = urllib.request.Request(url, headers=get_auth_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            if resp.status == 200:
                save_next_token(resp)
                if not silent:
                    print(f"📶 Связь с сервером ПК ({config['server_ip']}:{SYNC_PORT}) подтверждена! Ключ обновлён.")
                return True
    except Exception:
        if not silent:
            print(f"❌ Сервер ПК ({config['server_ip']}:{SYNC_PORT}) недоступен.")
    return False

def mobile_heartbeat_loop():
    """Раз в 3 минуты подаёт сигнал жизни серверу ПК, чтобы сбрасывать таймер 'ожидание N'."""
    while True:
        time.sleep(180)
        send_ping_to_pc(silent=True)


def load_stats():
    loaded = load_json_file(STATS_FILE, DEFAULT_STATS)
    for k, v in DEFAULT_STATS.items():
        if k not in loaded:
            loaded[k] = v
    return loaded

def save_stats(stats_data):
    save_json_file(STATS_FILE, stats_data)

def load_archive():
    return load_json_file(ARCHIVE_FILE, [])

def save_archive(arch_list):
    save_json_file(ARCHIVE_FILE, arch_list)

def load_aliases():
    return load_json_file(ALIASES_FILE, DEFAULT_ALIASES)

def save_aliases(al_dict):
    save_json_file(ALIASES_FILE, al_dict)

def log_activity_time(stats):
    now = datetime.now()
    h_str = str(now.hour)
    w_str = str(now.weekday())
    stats.setdefault("hourly_activity", {})[h_str] = stats.get("hourly_activity", {}).get(h_str, 0) + 1
    stats.setdefault("weekday_activity", {})[w_str] = stats.get("weekday_activity", {}).get(w_str, 0) + 1

def format_seconds(sec):
    if not sec or sec <= 0:
        return "0м" if config["lang"] == "ru" else "0m"
    sec = int(sec)
    days, rem = divmod(sec, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    parts = []
    if days > 0: parts.append(f"{days}д" if config["lang"] == "ru" else f"{days}d")
    if hours > 0: parts.append(f"{hours}ч" if config["lang"] == "ru" else f"{hours}h")
    if minutes > 0: parts.append(f"{minutes}м" if config["lang"] == "ru" else f"{minutes}m")
    if not parts and seconds > 0: parts.append(f"{seconds}с" if config["lang"] == "ru" else f"{seconds}s")
    return " ".join(parts) if parts else ("0м" if config["lang"] == "ru" else "0m")

def parse_args_smart(text):
    try:
        return shlex.split(text)
    except ValueError:
        return text.replace('"', '').replace("'", '').split()

def parse_comma_list(text):
    try:
        reader = csv.reader(io.StringIO(text), skipinitialspace=True)
        items = next(reader, [])
        return [item.strip() for item in items if item.strip()]
    except Exception:
        return [item.strip().strip('"').strip("'") for item in text.split(",") if item.strip()]

def safe_math_eval(expr):
    allowed_chars = set("0123456789+-*/().% ")
    if not set(expr).issubset(allowed_chars):
        return "❌ Ошибка: разрешены только цифры и знаки + - * / ( ) %"
    try:
        res = eval(expr, {"__builtins__": None}, {})
        return f"🧮 Результат: {res}"
    except Exception:
        return "❌ Ошибка в математическом выражении."

def xor_cipher(text, password):
    key = password.encode('utf-8')
    data = text.encode('utf-8')
    res = bytearray(b ^ key[i % len(key)] for i, b in enumerate(data))
    return base64.b64encode(res).decode('utf-8')

def xor_decipher(b64_text, password):
    try:
        key = password.encode('utf-8')
        data = base64.b64decode(b64_text.encode('utf-8'))
        res = bytearray(b ^ key[i % len(key)] for i, b in enumerate(data))
        return res.decode('utf-8')
    except Exception:
        return None
    
def read_note_interactive(note_name, note_item, current_content=None):
    raw_text = note_item.get("text", "")
    if note_item.get("encrypted"):
        pwd = input("🔐 Заметка защищена. Введите пароль: ").strip()
        decrypted = xor_decipher(raw_text, pwd)
        if decrypted is None:
            print(t("wrong_pass"))
            return
        raw_text = decrypted

    lines = raw_text.split("\n")
    page_size = 15
    total_pages = max(1, (len(lines) + page_size - 1) // page_size)
    current_page = 0
    wiki_links = re.findall(r'\[\[(.*?)\]\]', raw_text)

    while True:
        start_idx = current_page * page_size
        end_idx = start_idx + page_size
        print("\n" + "=== 📄 " + f" {note_name} ({current_page + 1}/{total_pages}) " + " ===")
        for i, line in enumerate(lines[start_idx:end_idx], start=start_idx + 1):
            print(f"[{i}] {line}")
        print("=" * 40)
        
        if wiki_links:
            print(f"🔗 Связанные заметки: {', '.join(wiki_links)}")
        if total_pages == 1 and not wiki_links:
            break
            
        nav = input("[n] след | [p] пред | [f слово] поиск | [w имя] ссылка | [Enter] выход: ").strip()
        nav_low = nav.lower()
        if nav_low == "n" and current_page < total_pages - 1:
            current_page += 1
        elif nav_low == "p" and current_page > 0:
            current_page -= 1
        elif nav_low.startswith("f "):
            q = nav[2:].strip().lower()
            matches = [f"[{idx}] {l}" for idx, l in enumerate(lines, 1) if q in l.lower()]
            print(f"🔍 Найдено ({len(matches)}):")
            for m in matches: print("  " + m)
            input("Нажмите Enter...")
        elif nav_low.startswith("w ") and current_content is not None:
            target_w = nav[2:].strip()
            if target_w in current_content and current_content[target_w].get("__type__") == "note":
                read_note_interactive(target_w, current_content[target_w], current_content)
                break
            else: print(t("err_not_found"))
        else: break

def edit_note_lines_interactive(note_name, note_item, data_tree):
    if note_item.get("encrypted"):
        print(t("already_enc"))
        return
    record_undo(data_tree)
    while True:
        lines = note_item.get("text", "").split("\n")
        print(f"\n✏️ РЕДАКТОР: [{note_name}]")
        for i, l in enumerate(lines, 1):
            print(f"  [{i}] {l}")
        print("-" * 35)
        cmd = input("[e N текст] заменить | [d N] удалить | [i N текст] вставить | [q] выход: ").strip()
        if cmd.lower() == "q" or not cmd:
            break
        parts = cmd.split(maxsplit=2)
        action = parts[0].lower()
        if len(parts) >= 2 and parts[1].isdigit():
            idx = int(parts[1]) - 1
            if action == "d" and 0 <= idx < len(lines):
                lines.pop(idx); note_item["text"] = "\n".join(lines)
                log_object_command(note_item, f"edit_line:{cmd}"); save_data(data_tree)
            elif action == "e" and len(parts) == 3 and 0 <= idx < len(lines):
                lines[idx] = parts[2]; note_item["text"] = "\n".join(lines)
                log_object_command(note_item, f"edit_line:{cmd}"); save_data(data_tree)
            elif action == "i" and len(parts) == 3 and 0 <= idx <= len(lines):
                lines.insert(idx, parts[2]); note_item["text"] = "\n".join(lines)
                log_object_command(note_item, f"edit_line:{cmd}"); save_data(data_tree)
            else: print("❌ Неверный номер строки.")
        else: print("❌ Неверный формат.")

def show_ascii_calendar(data_tree, month_num=None):
    now = datetime.now()
    year = now.year
    month = month_num if (month_num and 1 <= month_num <= 12) else now.month
    all_t = collect_all_tasks(data_tree)
    day_counts = {}
    for _, t_data, _ in all_t:
        dl = t_data.get("deadline")
        if dl:
            try:
                yp = dl.split(".")[-1]
                msk = "%H.%M %d.%m.%y" if len(yp) == 2 else "%H.%M %d.%m.%Y"
                dt = datetime.strptime(dl, msk)
                if dt.year == year and dt.month == month:
                    day_counts[dt.day] = day_counts.get(dt.day, 0) + 1
            except Exception: pass

    cal_matrix = calendar.monthcalendar(year, month)
    month_names = ["", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
    print(f"\n📅 КАЛЕНДАРЬ: {month_names[month]} {year}")
    print("="*38)
    print(" Пн   Вт   Ср   Чт   Пт   Сб   Вс")
    for week in cal_matrix:
        row_str = ""
        for day in week:
            if day == 0: row_str += "     "
            else:
                cnt = day_counts.get(day, 0)
                if cnt >= 3: row_str += f"!{day:02d}! "
                elif cnt > 0: row_str += f"[{day:02d}] "
                else: row_str += f" {day:02d}  "
        print(row_str)
    print("="*38)

def show_habit_matrix(stats):
    print("\n🟩 ПРИВЫЧКИ (14 дней):")
    print("="*45)
    habits = stats.get("habit_history", {})
    if not habits:
        print("  Нет данных по регулярным задачам.")
        print("="*45); return
    today = datetime.now().date()
    dates_14 = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, -1, -1)]
    for h_name, done_dates in habits.items():
        done_set = set(done_dates)
        grid = "".join(["🟩" if d in done_set else "⬜" for d in dates_14])
        print(f"  {h_name[:12]:<12} | {grid}")
    print("="*45)

def show_eisenhower_matrix(data_tree):
    all_t = collect_all_tasks(data_tree)
    now = datetime.now()
    q1, q2, q3, q4 = [], [], [], []
    for name, t_data, path in all_t:
        imp = t_data.get("importance", 0)
        is_important = imp >= 8
        is_urgent = (t_data.get("status") == "в процессе")
        if not is_urgent and t_data.get("deadline"):
            try:
                yp = t_data["deadline"].split(".")[-1]
                msk = "%H.%M %d.%m.%y" if len(yp) == 2 else "%H.%M %d.%m.%Y"
                if (datetime.strptime(t_data["deadline"], msk) - now).total_seconds() <= 172800:
                    is_urgent = True
            except Exception: pass
        label = f"{name} [В:{imp}]"
        if is_important and is_urgent: q1.append(label)
        elif is_important and not is_urgent: q2.append(label)
        elif not is_important and is_urgent: q3.append(label)
        else: q4.append(label)

    print("\n🧭 МАТРИЦА ЭЙЗЕНХАУЭРА:")
    print("="*45)
    print(f"🔥 1. Срочно и важно: {', '.join(q1) if q1 else 'Пусто'}")
    print(f"🎯 2. Не срочно, важно: {', '.join(q2) if q2 else 'Пусто'}")
    print(f"⚡ 3. Срочно, не важно: {', '.join(q3) if q3 else 'Пусто'}")
    print(f"🗑️ 4. Остальное: {', '.join(q4) if q4 else 'Пусто'}")
    print("="*45)
def get_extremes(usage_dict):
    if not usage_dict: return ("—", "—")
    most_c = max(usage_dict.items(), key=lambda x: x[1])
    least_c = min(usage_dict.items(), key=lambda x: x[1])
    return (f"{most_c[0]} ({most_c[1]})", f"{least_c[0]} ({least_c[1]})")

def draw_ascii_charts(stats):
    print("\n📈 АКТИВНОСТЬ ПО ДНЯМ:")
    days_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    w_act = stats.get("weekday_activity", {})
    max_w = max(w_act.values()) if w_act and max(w_act.values()) > 0 else 1
    for i, d_name in enumerate(days_names):
        val = w_act.get(str(i), 0)
        bar_len = int((val / max_w) * 15)
        print(f"  {d_name} | {'█' * bar_len + '░' * (15 - bar_len)} ({val})")

def print_full_statistics(stats, data_tree):
    all_t = collect_all_tasks(data_tree)
    active_ip = sum(1 for _, item, _ in all_t if item.get("status") == "в процессе")
    active_wait = sum(1 for _, item, _ in all_t if item.get("status") != "в процессе")
    avg_t = sum(stats["task_durations"]) / len(stats["task_durations"]) if stats["task_durations"] else 0
    avg_ip = sum(stats["in_progress_durations"]) / len(stats["in_progress_durations"]) if stats["in_progress_durations"] else 0
    avg_f = sum(stats["focus_durations"]) / len(stats["focus_durations"]) if stats["focus_durations"] else 0

    print("\n" + "📊" + "="*15 + " МОБИЛЬНАЯ СТАТИСТИКА " + "="*15)
    print(t("stats_path_msg"))
    print(f"  • Создано: {stats['tasks_created']} | Решено: {stats['tasks_resolved']}")
    print(f"  • Активных: {len(all_t)} (В процессе: {active_ip} | Ждут: {active_wait})")
    print(f"  • Среднее время задачи: {format_seconds(avg_t)} | В работе: {format_seconds(avg_ip)}")
    print(f"  • Заметок: {stats['notes_created']} | Инбоксов: {stats['inboxes_created']} | Связок: {stats['links_created']}")
    print(f"  • Чек-боксов: {stats['checks_completed']}/{stats['checks_created']}")
    print(f"  • Сессий фокуса: {stats['focus_sessions']} (Среднее: {format_seconds(avg_f)})")
    
    postpones = stats.get("deadline_postpones", {})
    chronic = [f"{k} ({v})" for k, v in postpones.items() if v >= 3]
    if chronic:
        print(f"  ⚠️ Висяки (3+ переносов): {', '.join(chronic)}")
    draw_ascii_charts(stats)
    print("="*52)
def count_files(node, recursive=False):
    content = node.get("__content__", {})
    count = len(content)
    if recursive:
        for item in content.values():
            if item.get("__type__") == "folder":
                count += count_files(item, recursive=True)
    return count

def get_time_left(deadline_str):
    if not deadline_str: return ""
    try:
        year_part = deadline_str.split(".")[-1]
        mask = "%H.%M %d.%m.%y" if len(year_part) == 2 else "%H.%M %d.%m.%Y"
        dl_time = datetime.strptime(deadline_str, mask)
        diff = dl_time - datetime.now()
        if diff.total_seconds() <= 0: return t("overdue")
        total_seconds = int(diff.total_seconds())
        days = total_seconds // 86400
        hours = (total_seconds % 86400) // 3600
        minutes = (total_seconds % 3600) // 60
        parts = [f"{days}d" if config["lang"] == "en" else f"{days}д"]
        if hours > 0 or days > 0: parts.append(f"{hours}h" if config["lang"] == "en" else f"{hours}ч")
        if minutes > 0 or not parts: parts.append(f"{minutes}m" if config["lang"] == "en" else f"{minutes}м")
        return " ".join(parts)
    except Exception: return ""

def update_deadline_importance(node):
    content = node.get("__content__", {})
    now = datetime.now()
    for item in content.values():
        if item.get("__type__") == "task" and item.get("deadline"):
            try:
                year_part = item["deadline"].split(".")[-1]
                mask = "%H.%M %d.%m.%y" if len(year_part) == 2 else "%H.%M %d.%m.%Y"
                dl_time = datetime.strptime(item["deadline"], mask)
                created_time = datetime.fromtimestamp(item.get("created_at", time.time()))
                if now > dl_time:
                    overdue_hours = int((now - dl_time).total_seconds() // 7200)
                    item["importance"] = item["base_importance"] + (overdue_hours + 1) * 10
                else:
                    total_dur = (dl_time - created_time).total_seconds()
                    elap_dur = (now - created_time).total_seconds()
                    if total_dur > 0 and elap_dur > 0:
                        steps = int(((elap_dur / total_dur) * 100) // 10)
                        if steps > 0 and item.get("importance_boost_rate", 0) > 0:
                            item["importance"] = item["base_importance"] + (steps * item["importance_boost_rate"])
            except Exception: pass
        elif item.get("__type__") == "folder":
            update_deadline_importance(item)

def display_content(current_folder_content):
    CURRENT_INDEX_MAP.clear()
    print("\n" + "="*50)
    if not current_folder_content:
        print(t("empty_folder"))
        print("="*50)
        return

    folders, in_progress_tasks, other_tasks, notes = {}, {}, {}, {}
    for name, item in current_folder_content.items():
        itype = item.get("__type__")
        if itype == "folder": folders[name] = item
        elif itype == "note": notes[name] = item
        elif itype == "task":
            if item.get("status") == "в процессе": in_progress_tasks[name] = item
            else: other_tasks[name] = item

    idx = 1
    if folders:
        print(t("folders_title"))
        for name, folder_data in folders.items():
            CURRENT_INDEX_MAP[str(idx)] = name
            print(f" [{idx}] 📂 {name} ({count_files(folder_data)}) - {count_files(folder_data, True)}")
            idx += 1

    if notes:
        if folders: print()
        print(t("notes_title"))
        for name, note_data in notes.items():
            CURRENT_INDEX_MAP[str(idx)] = name
            n_icon = "🔐 " if note_data.get("encrypted") else "📝 "
            print(f" [{idx}] {n_icon}{name}")
            idx += 1

    if in_progress_tasks:
        if folders or notes: print()
        print(t("tasks_in_progress"))
        for name, td in sorted(in_progress_tasks.items(), key=lambda x: x[1]["importance"], reverse=True):
            CURRENT_INDEX_MAP[str(idx)] = name
            desc = f" | {t('description_label')}: {td['description']}" if td.get('description') else ""
            dl_str = f" | ⏰ {get_time_left(td.get('deadline'))}" if td.get('deadline') else ""
            print(f" [{idx}] 🔥 {name} [{t('importance_label')}: {td['importance']}]{desc}{dl_str}")
            idx += 1

    if other_tasks:
        if folders or notes or in_progress_tasks: print()
        print(t("tasks_title"))
        for name, td in sorted(other_tasks.items(), key=lambda x: x[1]["importance"], reverse=True):
            CURRENT_INDEX_MAP[str(idx)] = name
            desc = f" | {t('description_label')}: {td['description']}" if td.get('description') else ""
            link = f" | 🔗 [См: {td['linked_note']}]" if td.get('linked_note') else ""
            dep = f" | 🔒 [Ждёт: {td['depends_on']}]" if td.get('depends_on') else ""
            dl_str = f" | ⏰ {get_time_left(td.get('deadline'))}" if td.get('deadline') else ""
            print(f" [{idx}] ✅ {name} [{t('importance_label')}: {td['importance']}]{desc}{link}{dep}{dl_str}")
            idx += 1
    print("="*50)

def resolve_numeric_shortcuts(raw_cmd):
    """Заменяет порядковый номер объекта, [2]... на его точное имя в кавычках."""
    stripped = raw_cmd.strip()
    # 1. Если пользователь ввёл просто одну цифру — возвращаем точное имя папки или заметки
    if stripped in CURRENT_INDEX_MAP:
        return CURRENT_INDEX_MAP[stripped]

    low = stripped.lower()
    # 2. Команды, где первым аргументом идёт имя объекта (можно заменить цифру на "имя")
    obj_cmds = [
        "\\процесс ", "\\process ", "\\завершить ", "\\complete ", "\\решено ", "\\resolved ",
        "\\править ", "\\edit ", "\\чек ", "\\check ", "\\дописать ", "\\append ",
        "\\дедлайн ", "\\deadline ", "\\оценка ", "\\estimate ", "\\повтор ", "\\repeat ",
        "\\разбить ", "\\split ", "\\зашифровать ", "\\encrypt ", "\\расшифровать ", "\\decrypt ",
        "\\изменить важность ", "\\change importance ", "\\изменить описание ", "\\change description ",
        "\\изменить название ", "\\change name ", "\\файл ", "\\file ", "\\открыть файл ", "\\open file ",
        "\\перенести ", "\\move ", "\\связать ", "\\link ", "\\требует ", "\\requires "
    ]
    for prefix in obj_cmds:
        if low.startswith(prefix):
            rest = stripped[len(prefix):].strip()
            parts = rest.split(maxsplit=1)
            if parts and parts[0] in CURRENT_INDEX_MAP:
                real_name = f'"{CURRENT_INDEX_MAP[parts[0]]}"'
                return stripped[:len(prefix)] + real_name + (f" {parts[1]}" if len(parts) > 1 else "")

    # 3. Массовое удаление по цифрам через запятую (\удалить 1, 3, 4)
    for del_pref in ["\\удалить ", "\\delete "]:
        if low.startswith(del_pref):
            items = [x.strip() for x in stripped[len(del_pref):].split(",")]
            resolved = [f'"{CURRENT_INDEX_MAP[x]}"' if x in CURRENT_INDEX_MAP else x for x in items]
            return stripped[:len(del_pref)] + ", ".join(resolved)

    return stripped

def print_help():
    print(t("help_title"))
    p = config.get("cmd_prefix", "\\")
    if config["lang"] == "ru":
        print("  • [Имя или номер] — открыть папку или прочитать заметку")
        print("  • обратно — вернуться на уровень назад (или выйти из Главного меню)")
        print("  • = [выражение] — встроенный калькулятор (пример: = 45 * 3 + 120)")
        print(f"  • {p}команды — этот список команд")
        print(f"  • {p}гайд — подробная энциклопедия по каждой команде")
        print(f"  • {p}префикс [символ] — сменить символ команд (например: {p}префикс .)")
        print(f"  • {p}сервер [IP] — задать локальный IP-адрес ПК (напр. {p}сервер 192.168.1.45)")
        print(f"  • {p}привязать \"имя\" [PIN] — зарегистрировать телефон по коду от Ангела")
        print(f"  • {p}пуш — отправить базу, архив и статистику на ПК по Wi-Fi")
        print(f"  • {p}пулл — скачать свежую базу данных с ПК на телефон")
        print(f"  • {p}обновить код — скачать обновления скриптов с ПК навсегда")
        print(f"  • {p}пинг — проверить связь с сервером ПК")
        print(f"  • {p}русский — переключить интерфейс на русский язык")
        print(f"  • {p}english — переключить интерфейс на английский язык")
        print(f"  • {p}выйти — завершить работу мобильного органайзера")
        print(f"  • {p}создать \"имя\" — создать новую папку")
        print(f"  • {p}создать задачу \"имя\" [важность] [дата] [буст] \"описание\" — создать задачу")
        print(f"  • {p}создать шаблон \"папка\" \"шаблон\" — сохранить папку как шаблон")
        print(f"  • {p}шаблон \"шаблон\" \"новое имя\" — развернуть шаблон ('учёба', 'проект')")
        print(f"  • {p}разбить \"имя задачи\" [частей] — разделить задачу на цепочку подзадач")
        print(f"  • {p}удалить \"имя 1\", \"имя 2\" — удалить объекты через запятую")
        print(f"  • {p}перенести \"имя\" в \"папка\" — переместить объект в другую папку")
        print(f"  • {p}фильтр [условие] [действие] — массовое удаление или перенос задач")
        print(f"  • {p}процесс \"имя\" — перевести задачу в активную работу")
        print(f"  • {p}завершить \"имя\" — поставить выполнение задачи на паузу")
        print(f"  • {p}решено \"имя\" — закрыть задачу и перенести в Архив")
        print(f"  • {p}дедлайн \"имя\" [время дата] [буст] — установить или перенести срок")
        print(f"  • {p}оценка \"имя\" [минут] — задать примерное время на выполнение")
        print(f"  • {p}требует \"Задача А\" от \"Задача Б\" — заблокировать А до решения Б")
        print(f"  • {p}повтор \"имя\" [дней] — сделать задачу регулярной")
        print(f"  • {p}изменить важность \"имя\" [число] — изменить приоритет задачи")
        print(f"  • {p}изменить описание \"имя\" \"текст\" — изменить описание задачи")
        print(f"  • {p}изменить название \"старое\" \"новое\" — переименовать объект")
        print(f"  • {p}написать \"имя\" \"текст\" — создать текстовую заметку")
        print(f"  • {p}дописать \"имя\" \"текст\" — добавить строку в конец заметки")
        print(f"  • {p}править \"имя\" — запустить построчный редактор заметки")
        print(f"  • {p}чек \"имя заметки\" [номер строки] — переключить галочку [ ] / [x]")
        print(f"  • {p}связать \"задача\" с \"заметка\" — прикрепить конспект к задаче")
        print(f"  • {p}инбокс [текст] — быстро сохранить мысль в папку заметок")
        print(f"  • {p}зашифровать \"имя заметки\" [пароль] — зашифровать текст заметки")
        print(f"  • {p}расшифровать \"имя заметки\" [пароль] — снять пароль с заметки")
        print(f"  • {p}разобрать текст — запустить NLP-анализатор для разбора речи")
        print(f"  • {p}туннель — режим фокусировки (только 1 главная задача на экране)")
        print(f"  • {p}план на день — список срочных задач с подсчётом часов")
        print(f"  • {p}расписание [ЧЧ.ММ] — автоматический почасовой график (Time-blocking)")
        print(f"  • {p}календарь [месяц 1-12] — визуальная сетка дедлайнов на месяц")
        print(f"  • {p}матрица приоритетов — раскладка дел по Матрице Эйзенхауэра")
        print(f"  • {p}матрица — трекер регулярности привычек за последние 14 дней")
        print(f"  • {p}спринт — мастер недельного планирования")
        print(f"  • {p}итоги дня — мастер вечерней рефлексии с записью в дневник")
        print(f"  • {p}статистика — подробная аналитика, графики и детектор висяков")
        print(f"  • {p}архив — просмотр списка всех решённых задач")
        print(f"  • {p}восстановить \"имя\" — вернуть задачу из архива в текущую папку")
        print(f"  • {p}задачи [папка] — сводный список всех задач в папке или во всей базе")
        print(f"  • {p}глобальный поиск [запрос] — поиск по всем папкам и текстам")
        print(f"  • {p}телепорт \"имя\" — мгновенный переход в папку с найденным объектом")
        print(f"  • {p}фокус [\"задача\"] [минуты] — запустить таймер концентрации")
        print(f"  • {p}алиас [сокращение] \"[команда]\" — создать быстрый псевдоним")
        print(f"  • {p}отменить — отменить последнее изменение базы данных")
        print(f"  • {p}сохранить [1-10] — сохранить базу в резервный слот")
        print(f"  • {p}запустить [1-10] — загрузить базу из резервного слота")
        print(f"  • {p}дерево [слот] — показать полную иерархию папок и задач")
        print(f"  • {p}проверить базу — диагностика ошибок в базе данных")
        print(f"  • {p}лечить базу — автоматическое исправление найденных ошибок")
        print(f"  • {p}пересобрать все — реконструировать все объекты из истории команд")
        print(f"  • {p}лечить \"имя\" [1-4] — точечное лечение конкретного объекта")
    else:
        print("  • [Name or Number] — open folder or read note")
        print("  • back — go back one level (or exit from Main menu)")
        print("  • = [expression] — built-in calculator (e.g., = 45 * 3 + 120)")
        print(f"  • {p}commands — show this command list")
        print(f"  • {p}guide — detailed encyclopedia for every command")
        print(f"  • {p}prefix [char] — change command prefix symbol (e.g., {p}prefix .)")
        print(f"  • {p}server [IP] — set PC local IP address (e.g., {p}server 192.168.1.45)")
        print(f"  • {p}pair \"name\" [PIN] — pair phone using PIN from PC Guardian Angel")
        print(f"  • {p}push — send mobile DB, archive & stats to PC over Wi-Fi")
        print(f"  • {p}pull — download latest DB from PC to phone")
        print(f"  • {p}update — permanently download and apply script updates from PC")
        print(f"  • {p}ping — check connection to the PC server")
        print(f"  • {p}русский — switch interface to Russian")
        print(f"  • {p}english — switch interface to English")
        print(f"  • {p}exit — close mobile organizer")
        print(f"  • {p}create \"name\" — create a new folder")
        print(f"  • {p}create task \"name\" [prio] [date] [boost] \"desc\" — create a task")
        print(f"  • {p}create template \"folder\" \"template\" — save folder as template")
        print(f"  • {p}template \"template\" \"new name\" — deploy template ('study', 'project')")
        print(f"  • {p}split \"task\" [parts] — split task into chained subtasks")
        print(f"  • {p}delete \"name 1\", \"name 2\" — delete comma-separated items")
        print(f"  • {p}move \"name\" to \"folder\" — move object to another folder")
        print(f"  • {p}filter [condition] [action] — batch delete or move tasks")
        print(f"  • {p}process \"name\" — set task status to in progress")
        print(f"  • {p}complete \"name\" — pause task execution")
        print(f"  • {p}resolved \"name\" — close task and move to Archive")
        print(f"  • {p}deadline \"name\" [time date] [boost] — set or update deadline")
        print(f"  • {p}estimate \"name\" [minutes] — set estimated duration")
        print(f"  • {p}requires \"Task A\" from \"Task B\" — block A until B is resolved")
        print(f"  • {p}repeat \"name\" [days] — set recurring interval")
        print(f"  • {p}change importance \"name\" [number] — update task priority")
        print(f"  • {p}change description \"name\" \"text\" — update task description")
        print(f"  • {p}change name \"old\" \"new\" — rename object")
        print(f"  • {p}write \"name\" \"text\" — create a text note")
        print(f"  • {p}append \"name\" \"text\" — append line to note")
        print(f"  • {p}edit \"name\" — launch line-by-line note editor")
        print(f"  • {p}check \"note\" [line] — toggle checkbox [ ] / [x]")
        print(f"  • {p}link \"task\" with \"note\" — attach note to task")
        print(f"  • {p}inbox [text] — quick save thought to notes folder")
        print(f"  • {p}encrypt \"note\" [password] — encrypt note text")
        print(f"  • {p}decrypt \"note\" [password] — decrypt note text")
        print(f"  • {p}parse text — run NLP engine to parse speech")
        print(f"  • {p}zen — tunnel vision mode (single top-priority task)")
        print(f"  • {p}today — urgent tasks list with time calculation")
        print(f"  • {p}schedule [HH.MM] — automatic time-blocking schedule")
        print(f"  • {p}calendar [month 1-12] — visual monthly deadline grid")
        print(f"  • {p}eisenhower — Eisenhower priority matrix")
        print(f"  • {p}habits — 14-day habit regularity tracker")
        print(f"  • {p}sprint — weekly planning wizard")
        print(f"  • {p}review — evening reflection wizard to diary")
        print(f"  • {p}stats — detailed analytics, charts & chronic tasks")
        print(f"  • {p}archive — view all resolved tasks")
        print(f"  • {p}restore \"name\" — restore task from archive to current folder")
        print(f"  • {p}tasks [folder] — summary task list for folder or entire DB")
        print(f"  • {p}global search [query] — search across all folders and texts")
        print(f"  • {p}teleport \"name\" — instant jump to object's folder")
        print(f"  • {p}focus [\"task\"] [minutes] — start concentration timer")
        print(f"  • {p}alias [short] \"[command]\" — create command shortcut")
        print(f"  • {p}undo — revert last database change")
        print(f"  • {p}save [1-10] — save DB to backup slot")
        print(f"  • {p}run [1-10] — load DB from backup slot")
        print(f"  • {p}tree [slot] — display full hierarchy of folders and tasks")
        print(f"  • {p}health — run database diagnostics")
        print(f"  • {p}repair — auto-fix found database issues")
        print(f"  • {p}rebuild all — reconstruct all objects from command history")
        print(f"  • {p}heal \"name\" [1-4] — targeted repair of specific object")

def print_guide():
    p = config.get("cmd_prefix", "\\")
    print("\n" + "📘" + "="*15 + " ПОДРОБНАЯ МОБИЛЬНАЯ ЭНЦИКЛОПЕДИЯ " + "="*15)
    if config["lang"] == "ru":
        print(f"""
1. НАСТРОЙКА ТЕЛЕФОНА, СИНХРОНИЗАЦИЯ ПО WI-FI И ОБНОВЛЕНИЯ:
• {p}префикс [символ] — меняет символ запуска команд (например: {p}префикс .), чтобы на
    экранной клавиатуре не приходилось постоянно переключаться на спецсимволы.
• {p}сервер [IP] — сохраняет локальный Wi-Fi IP-адрес вашего ноутбука (указан в окне
    Ангела-хранителя на ПК, например: {p}сервер 192.168.1.45).
• {p}привязать "Имя" [PIN] — регистрирует телефон на сервере ПК по одноразовому
    PIN-коду (получается командой 'пин' в окне Ангела). При каждом обмене данными
    телефон получает новый одноразовый ключ безопасности (Rolling Token).
• {p}пуш — отправляет мобильную базу, архив и статистику на ноутбук в песочницу.
    Чтобы применить их на ПК, введите там команду \\синхронизировать.
• {p}пулл — скачивает свежую базу данных с ноутбука на телефон (старая мобильная
    версия автоматически сохраняется в резервный слот #10).
• {p}обновить код — запускает внешний модуль updater.py, который скачивает свежие
    версии скриптов с ноутбука, перезаписывает файлы на диске навсегда и перезапускает
    мобильный органайзер.
• {p}пинг — отправляет тестовый запрос на сервер ПК, подтверждает наличие связи,
    обновляет одноразовый ключ доступа и сбрасывает счётчик пропусков в режиме ожидания.

2. БАЗОВЫЕ ПРАВИЛА И НАВИГАЦИЯ:
• Кавычки: Любое имя папки, задачи или текст, состоящие из 2 и более слов, ОБЯЗАТЕЛЬНО
    берите в двойные кавычки: "моя задача", "важные дела".
• Открытие по имени или номеру: Введите имя или порядковый номер, [2]... папки, чтобы
    войти в неё, или заметки — чтобы открыть построчное чтение (клавиши внутри:
    n — след. стр., p — пред. стр., f слово — поиск в тексте, w имя — [[wiki-ссылка]]).
• обратно — шаг назад на уровень выше (из Главного меню завершает работу программы).
• = [выражение] — встроенный калькулятор (пример: = (120 + 45) / 3).

3. СОЗДАНИЕ, ШАБЛОНЫ И РЕДАКТИРОВАНИЕ ОБЪЕКТОВ:
• {p}создать "имя" — создаёт пустую папку в текущем разделе.
• {p}создать задачу "имя" [важность] [время дата] [буст] "описание":
    - [важность]: целое число (например, 10). Чем выше число, тем выше задача в списке.
    - [время дата]: срок сдачи (формат: 19.00 29.12.26 или просто 29.12.26 — тогда время
    автоматически ставится на 23.59). Можно пропустить.
    - [буст]: число, на которое растёт важность каждые 10% прошедшего до дедлайна времени.
    При просрочке система начисляет штраф +10 к важности каждые 2 часа.
• {p}создать шаблон "имя папки" "имя шаблона" — запоминает всю структуру указанной папки
    (вложенные папки, задачи и заметки) как многоразовый шаблон.
• {p}шаблон "имя шаблона" "новое имя" — разворачивает сохранённый шаблон (также доступны
    два встроенных шаблона: "учёба" и "проект").
• {p}разбить "имя задачи" [частей] — делит крупную задачу на N этапов (от 2 до 15) и
    автоматически связывает их цепочкой зависимостей друг за другом.
• {p}изменить важность "имя" [число] — изменяет базовый приоритет задачи.
• {p}изменить описание "имя" "текст" — обновляет текст описания задачи.
• {p}изменить название "старое" "новое" — переименовывает папку, задачу или заметку.
• {p}перенести "имя" в "папка" — перемещает задачу или заметку в любую папку дерева.
• {p}удалить "имя 1", "имя 2" — удаляет объекты (можно указывать номера через запятую;
    нельзя удалить задачу со статусом 'в процессе').
• {p}фильтр [условие] [действие] — массовая обработка задач в текущей папке. Условия:
    'просрочено', 'важность < 5', 'важность > 10'. Действия: 'удалить' или 'в "папка"'.
4. ЖИЗНЕННЫЙ ЦИКЛ ЗАДАЧ:
• {p}процесс "имя" — переводит задачу в активную работу и поднимает её в самый верх списка.
• {p}завершить "имя" — ставит задачу на паузу и записывает затраченное время в статистику.
• {p}решено "имя" — закрывает задачу и переносит её в {p}архив (откуда её можно вернуть
    командой {p}восстановить "имя").
• {p}дедлайн "имя" [время дата] [буст] — ставит или переносит срок (3+ переноса фиксируются
    в статистике как 'хронический висяк').
• {p}оценка "имя" [минут] — задаёт ожидаемое время на задачу (используется в расписании).
• {p}требует "Задача А" от "Задача Б" — запрещает брать Задачу А в работу, пока не решена Б.
• {p}повтор "имя" [дней] — делает задачу регулярной: после нажатия {p}решено она
    пересоздаётся со сдвигом дедлайна на указанное число дней и отмечается в {p}матрица.

5. ЗАМЕТКИ, ШИФРОВАНИЕ И СЕМАНТИЧЕСКИЙ NLP-АНАЛИЗАТОР:
• {p}написать "имя" "текст" — создаёт новую текстовую заметку в текущей папке.
• {p}дописать "имя" "текст" — добавляет новую строку в конец заметки. Строки вида
    "- [ ] пункт" превращаются в интерактивные чек-листы.
• {p}править "имя" — построчный редактор заметки (команды внутри: e N текст — заменить
    строку N, d N — удалить строку N, i N текст — вставить строку перед N, q — выход).
• {p}чек "имя заметки" [номер строки] — переключает галочку [ ] / [x] в чек-листе.
• {p}связать "задача" с "заметка" — прикрепляет конспект к задаче для быстрого доступа.
• {p}инбокс [текст] — мгновенно сохраняет мысль в папку 'заметки' с отметкой времени.
• {p}зашифровать "имя" [пароль] — шифрует текст заметки алгоритмом XOR+Base64.
• {p}расшифровать "имя" [пароль] — снимает пароль и расшифровывает заметку.
• {p}разобрать текст — запускает локальный NLP-движок, который анализирует живую речь
    или список, отсеивает отрицания, выделяет даты/приоритеты и сам раскладывает задачи
    и заметки по подходящим папкам.

6. ПЛАНИРОВАНИЕ, АНАЛИТИКА И ДОКТОР:
• {p}туннель — режим максимальной концентрации (на экране остаётся только 1 главная задача).
• {p}план на день — список срочных задач (в процессе + ближайшие 48ч) с подсчётом часов.
• {p}расписание [ЧЧ.ММ] — автоматический почасовой график (Time-blocking) с перерывами.
• {p}календарь [месяц 1-12] — календарь месяца с подсветкой дедлайнов [ДД] и завалов !ДД!.
• {p}матрица приоритетов — автоматическая раскладка всех дел по Матрице Эйзенхауэра.
• {p}матрица — визуальный трекер регулярности привычек за последние 14 дней.
• {p}спринт — мастер недельного планирования с повышением приоритета Топ-5 задач.
• {p}итоги дня — мастер вечерней рефлексии с автоматической записью в папку 'дневник'.
• {p}статистика — подробная аналитика, графики активности и детектор хронических висяков.
• {p}архив — просмотр всех закрытых задач с датой выполнения.
• {p}восстановить "имя" — возврат закрытой задачи из архива в текущую папку.
• {p}задачи [папка] — сводный список всех задач внутри указанной папки или всей базы.
• {p}глобальный поиск [запрос] — сквозной поиск по всем папкам, задачам и текстам заметок.
• {p}телепорт "имя" — мгновенный переход в папку, где лежит найденный объект.
• {p}фокус ["задача"] [минуты] — таймер обратного отсчёта с привязкой времени к задаче.
• {p}алиас [сокращение] "[команда]" — создание собственного быстрого сокращения команды.
• {p}отменить — откат последнего действия в базе данных (до 20 шагов назад).
• {p}сохранить [1-10] — сохранение текущей базы в один из 10 резервных слотов.
• {p}запустить [1-10] — загрузка базы из резервного слота (текущая уходит в этот же слот).
• {p}дерево [слот] — вывод полной иерархии папок, заметок и задач.
• {p}проверить базу — диагностика ошибок, битых ссылок и дат в базе данных.
• {p}лечить базу — автоматическое исправление найденных проблем.
• {p}пересобрать все — реконструкция всех объектов из их хронологического журнала команд.
• {p}лечить "имя" [1-4] — точечный ремонт конкретной задачи или ветки папок.
""")
    else:
        print(f"""
1. MOBILE SETUP, WI-FI SYNC & UPDATES:
   • {p}prefix [char] — changes the command prefix symbol (e.g., {p}prefix .) for faster
     typing on mobile keyboards.
   • {p}server [IP] — saves your PC's local Wi-Fi IP address (shown in the Guardian Angel
     window on PC, e.g., {p}server 192.168.1.45).
   • {p}pair "Name" [PIN] — registers this phone on the PC server using a one-time PIN
     (generated via 'пин' in Angel). Every request rotates a one-time Rolling Token.
   • {p}push — sends mobile database, archive, and stats to the PC sandbox over Wi-Fi.
   • {p}pull — downloads the latest database from your PC (old mobile DB goes to slot #10).
   • {p}update — launches external updater.py to permanently overwrite local scripts with
     fresh versions from your PC and restarts the app.
   • {p}ping — sends a test signal to the PC server, verifies connection, rotates the
     one-time access token, and resets the miss counter in standby wait mode.

2. CORE RULES & NAVIGATION:
   • Quotes: Wrap any multi-word folder, task, or text in double quotes: "my task".
   • Opening: Type a folder/note name or its index number, [2]... to open it. Inside notes:
     n — next page, p — prev page, f word — in-text search, w name — follow [[wiki-link]].
   • back — go up one level (exits program from Main menu).
   • = [expression] — built-in math calculator (e.g., = (120 + 45) / 3).

3. CREATION, TEMPLATES & EDITING:
   • {p}create "name" — create a new empty folder.
   • {p}create task "name" [prio] [time date] [boost] "desc" — create a task. Date format:
     HH.MM DD.MM.YY or DD.MM.YY (defaults to 23.59). Overdue tasks gain +10 every 2 hours.
   • {p}create template "folder" "template" — save any folder structure as a reusable template.
   • {p}template "template" "new name" — deploy custom or built-in ('study', 'project') template.
   • {p}split "task" [parts] — split a large task into N chained subtasks (2 to 15).
   • {p}change importance "name" [number] — update task base priority.
   • {p}change description "name" "text" — update task description.
   • {p}change name "old" "new" — rename folder, task, or note.
   • {p}move "name" to "folder" — move object to another folder in the tree.
   • {p}delete "name 1", "name 2" — delete objects by name or index (cannot delete in-progress).
   • {p}filter [condition] [action] — batch delete or move tasks ('overdue', 'importance < 5').

4. TASK WORKFLOW:
   • {p}process "name" — set task status to in progress and pin it to the top.
   • {p}complete "name" — pause task and record active duration in stats.
   • {p}resolved "name" — close task and move it to {p}archive.
   • {p}deadline "name" [time date] [boost] — set or postpone deadline (3+ postpones flagged).
   • {p}estimate "name" [minutes] — set expected duration for scheduling.
   • {p}requires "Task A" from "Task B" — block Task A until Task B is resolved.
   • {p}repeat "name" [days] — make task recurring upon resolution and log to {p}habits.

5. NOTES, ENCRYPTION & SEMANTIC NLP ENGINE:
   • {p}write "name" "text" — create a new text note.
   • {p}append "name" "text" — append line to note ('- [ ] item' becomes a checklist).
   • {p}edit "name" — line-by-line note editor (e N text, d N, i N text, q).
   • {p}check "note" [line] — toggle "- [ ]" / "- [x]" checklist items.
   • {p}link "task" with "note" — attach a note to a task.
   • {p}inbox [text] — quick save thought to notes folder with timestamp.
   • {p}encrypt "note" [password] — encrypt note text using XOR+Base64.
   • {p}decrypt "note" [password] — decrypt note text.
   • {p}parse text — run local NLP Engine to parse speech/lists into categorized items.

6. PLANNING, ANALYTICS & DOCTOR:
   • {p}zen — tunnel vision mode (shows only 1 top-priority task).
   • {p}today — smart plan for today (in-progress + next 48 hours) with hour totals.
   • {p}schedule [HH.MM] — automatic time-blocking schedule with 10-min breaks.
   • {p}calendar [month 1-12] — monthly calendar grid highlighting deadlines [DD] and !DD!.
   • {p}eisenhower — automatic Eisenhower priority matrix.
   • {p}habits — 14-day habit regularity matrix.
   • {p}sprint — weekly planning wizard boosting Top-5 tasks.
   • {p}review — evening reflection wizard saving to 'diary'.
   • {p}stats — detailed analytics, activity charts, and chronic task detector.
   • {p}archive — view all resolved tasks.
   • {p}restore "name" — restore resolved task from archive to current folder.
   • {p}tasks [folder] — summary task list for folder or entire database.
   • {p}global search [query] — search across all folders, tasks, and notes.
   • {p}teleport "name" — instant jump to object's folder.
   • {p}focus ["task"] [minutes] — countdown focus timer linked to a task.
   • {p}alias [short] "[command]" — create custom command shortcut.
   • {p}undo — revert last database change (up to 20 steps).
   • {p}save [1-10] — save database to backup slot.
   • {p}run [1-10] — load database from backup slot.
   • {p}tree [slot] — display full hierarchy tree.
   • {p}health — run database integrity diagnostics.
   • {p}repair — auto-fix found database issues.
   • {p}rebuild all — reconstruct all objects from command history.
   • {p}heal "name" [1-4] — targeted repair of specific task or folder branch.
""")
    print("="*66)



def translate_default_folders(node, to_lang):
    content = node.get("__content__", {})
    mapping = {
        "en": {"дела": "tasks", "важные дела": "important tasks", "не важные дела": "unimportant tasks", "заметки": "notes", "дневник": "diary"},
        "ru": {"tasks": "дела", "important tasks": "важные дела", "unimportant tasks": "не важные дела", "notes": "заметки", "diary": "дневник"}
    }
    c_map = mapping.get(to_lang, {})
    new_content = {}
    for old_name, item in content.items():
        new_name = c_map.get(old_name, old_name)
        if item.get("__type__") == "folder": translate_default_folders(item, to_lang)
        new_content[new_name] = item
    node["__content__"] = new_content

def load_data():
    return load_json_file(DB_FILE, DEFAULT_DATA)

def save_data(data_to_save):
    save_json_file(DB_FILE, data_to_save)

def get_today_tasks_list(data_tree):
    all_t = collect_all_tasks(data_tree)
    now = datetime.now()
    plan_tasks = []
    for name, task_data, path in all_t:
        is_ip = task_data.get("status") == "в процессе"
        is_urgent = False
        if task_data.get("deadline"):
            try:
                yp = task_data["deadline"].split(".")[-1]
                msk = "%H.%M %d.%m.%y" if len(yp) == 2 else "%H.%M %d.%m.%Y"
                dl_dt = datetime.strptime(task_data["deadline"], msk)
                if (dl_dt - now).total_seconds() <= 172800: is_urgent = True
            except Exception: pass
        if is_ip or is_urgent: plan_tasks.append((name, task_data, path))
    return sorted(plan_tasks, key=lambda x: x[1]["importance"], reverse=True)

def generate_daily_plan(data_tree):
    plan_tasks = get_today_tasks_list(data_tree)
    print(f"\n{t('today_title')}")
    print("="*45)
    if not plan_tasks: print(f"  {t('no_tasks')}")
    else:
        total_mins = 0
        for name, td, path in plan_tasks:
            icon = "🔥" if td.get("status") == "в процессе" else "⚡"
            est = td.get("est_minutes", 30); total_mins += est
            dl_info = f" | ⏰ {get_time_left(td.get('deadline'))}" if td.get("deadline") else ""
            print(f"  {icon} {name} [В:{td['importance']}] [~{est}м]{dl_info}")
        hours, mins = divmod(total_mins, 60)
        print("-" * 45)
        print(f"📊 Нагрузка: ~{hours}ч {mins}м ({len(plan_tasks)} задач)")
    print("="*45)

def generate_time_blocking_schedule(data_tree, start_time_str=None):
    plan_tasks = get_today_tasks_list(data_tree)
    if not plan_tasks: print(f"\n{t('no_tasks')}"); return
    current_dt = datetime.now()
    if start_time_str:
        try:
            parsed_t = datetime.strptime(start_time_str, "%H.%M")
            current_dt = current_dt.replace(hour=parsed_t.hour, minute=parsed_t.minute, second=0)
        except ValueError: print(t("err_deadline_format")); return
    print("\n🗓️ РАСПИСАНИЕ ДНЯ:")
    print("="*45)
    for idx, (name, td, path) in enumerate(plan_tasks, 1):
        duration = td.get("est_minutes", 30)
        end_dt = current_dt + timedelta(minutes=duration)
        print(f"  {current_dt.strftime('%H:%M')}-{end_dt.strftime('%H:%M')} | 🎯 {name} ({duration}м)")
        current_dt = end_dt + timedelta(minutes=10)
        if idx < len(plan_tasks): print(f"  {end_dt.strftime('%H:%M')}-{current_dt.strftime('%H:%M')} | ☕ Перерыв (10м)")
    print("="*45)

def run_tunnel_vision(data_tree, stats, archive):
    while True:
        all_t = collect_all_tasks(data_tree)
        if not all_t:
            print("\n🎉 Все задачи выполнены!"); break
        sorted_t = sorted(all_t, key=lambda x: (x[1].get("status") == "в процессе", x[1]["importance"]), reverse=True)
        top_name, top_data, top_path = sorted_t[0]
        print("\n" + "🎯" + "="*15 + " ТУННЕЛЬНОЕ ЗРЕНИЕ " + "="*15)
        print(f"Путь: {top_path}")
        print(f"ЗАДАЧА: {top_name} [Важность: {top_data['importance']}]")
        if top_data.get("description"): print(f"Описание: {top_data['description']}")
        if top_data.get("deadline"): print(f"Дедлайн: {top_data['deadline']} ({get_time_left(top_data['deadline'])})")
        print("="*49)
        act = input("[1] В процесс | [2] Решено | [3] Фокус 25м | [0] Выход: ").strip()
        if act == "1":
            record_undo(data_tree); top_data["status"] = "в процессе"; top_data["started_at"] = time.time(); save_data(data_tree)
        elif act == "2":
            record_undo(data_tree); top_data["closed_at"] = datetime.now().strftime("%H:%M %d.%m.%Y")
            archive.append({"name": top_name, "data": copy.deepcopy(top_data)}); save_archive(archive)
            find_and_remove_node(data_tree, top_name)
            stats["tasks_resolved"] += 1; stats["files_deleted"] += 1; save_stats(stats); save_data(data_tree)
            print("🎉 Закрыто!")
        elif act == "3": start_focus_timer("25", "мин", stats)
        else: break

def run_weekly_sprint(data_tree, archive):
    print("\n🏃 НЕДЕЛЬНЫЙ СПРИНТ:")
    print("="*45)
    print(f"  • В архиве: {len(archive)} | Активных задач: {len(collect_all_tasks(data_tree))}")
    all_t = collect_all_tasks(data_tree)
    if all_t:
        print("\nТоп-5 задач на неделю:")
        for i, (name, td, path) in enumerate(sorted(all_t, key=lambda x: x[1]["importance"], reverse=True)[:5], 1):
            print(f"  {i}. {name} [В:{td['importance']}]")
        if input("\nПоднять приоритет (+3) для Топ-5? (y/n): ").strip().lower() == "y":
            record_undo(data_tree)
            for name, td, _ in sorted(all_t, key=lambda x: x[1]["importance"], reverse=True)[:5]:
                td["base_importance"] += 3; td["importance"] += 3
            save_data(data_tree); print("✅ Обновлено!")
    print("="*45)

def run_evening_review(data_tree, archive):
    print("\n🌙 ИТОГИ ДНЯ:")
    q1 = input("1. Главное за сегодня: ").strip()
    q2 = input("2. Что мешало: ").strip()
    q3 = input("3. Фокус на завтра: ").strip()
    today_str = datetime.now().strftime("%d.%m.%Y")
    diary_node = find_folder_node(data_tree, "дневник") or find_folder_node(data_tree, "diary")
    if diary_node:
        record_undo(data_tree)
        report = f"Дата: {today_str}\n- Главное: {q1}\n- Помехи: {q2}\n- Завтра: {q3}"
        diary_node["__content__"][f"Итоги_{today_str}"] = {"__type__": "note", "text": report, "created_at": time.time()}
        save_data(data_tree); print("📔 Сохранено в 'дневник'!")

def build_teleport_cache(node, current_path_list=None):
    if current_path_list is None: current_path_list = []
    content = node.get("__content__", {})
    for name, item in content.items():
        itype = item.get("__type__")
        if itype == "folder":
            new_list = current_path_list + [name]
            SEARCH_TELEPORT_CACHE[name.lower()] = list(new_list)
            build_teleport_cache(item, new_list)
        elif itype in ["task", "note"]:
            SEARCH_TELEPORT_CACHE[name.lower()] = list(current_path_list)

def collect_all_tasks(node, current_path=""):
    tasks = []
    content = node.get("__content__", {})
    for name, item in content.items():
        if item.get("__type__") == "task":
            tasks.append((name, item, current_path if current_path else t("main_menu")))
        elif item.get("__type__") == "folder":
            new_path = f"{current_path} ➔ {name}" if current_path else name
            tasks.extend(collect_all_tasks(item, new_path))
    return tasks

def render_tree(node, prefix="", is_last=True):
    content = node.get("__content__", {})
    items = list(content.items())
    for i, (name, item) in enumerate(items):
        last_item = (i == len(items) - 1)
        connector = "└── " if last_item else "├── "
        itype = item.get("__type__")
        icon = "📂 " if itype == "folder" else ("📝 " if itype == "note" else "✅ ")
        extra = f" [В:{item.get('importance')}]" if itype == "task" else ""
        print(prefix + connector + icon + name + extra)
        if itype == "folder":
            render_tree(item, prefix + ("    " if last_item else "│   "), last_item)

def smart_search(node, query, is_tag=False, current_path_list=None):
    if current_path_list is None: current_path_list = []
    results = []
    content = node.get("__content__", {})
    q = query.lower()
    for name, item in content.items():
        itype = item.get("__type__")
        path_str = " ➔ ".join(current_path_list) if current_path_list else t("main_menu")
        if itype == "task":
            match = (q in item.get("status", "") or q in f"важность: {item.get('importance', '')}" or q in item.get("description", "").lower()) if is_tag else (q in name.lower() or q in item.get("description", "").lower())
            if match: results.append(("task", name, item, path_str))
        elif itype == "note":
            if (not item.get("encrypted") and (q in name.lower() or q in item.get("text", "").lower())) or (item.get("encrypted") and q in name.lower()):
                results.append(("note", name, item, path_str))
        elif itype == "folder":
            new_path_list = current_path_list + [name]
            if not is_tag and q in name.lower(): results.append(("folder", name, item, path_str))
            results.extend(smart_search(item, query, is_tag, new_path_list))
    return results

def find_and_remove_node(tree, target_name):
    content = tree.get("__content__", {})
    if target_name in content: return content.pop(target_name)
    for item in content.values():
        if item.get("__type__") == "folder":
            found = find_and_remove_node(item, target_name)
            if found: return found
    return None

def find_folder_node(tree, target_folder):
    if target_folder == t("main_menu") or target_folder.lower() == "main menu": return tree
    content = tree.get("__content__", {})
    if target_folder in content and content[target_folder]["__type__"] == "folder": return content[target_folder]
    for item in content.values():
        if item.get("__type__") == "folder":
            found = find_folder_node(item, target_folder)
            if found: return found
    return None

def generate_unique_name(current_content, base_name):
    if base_name.lower() in ["обратно", "back"]: print(t("err_back_name")); return None
    if base_name not in current_content: return base_name
    print(t("warn_exists"))
    if input(t("prompt_suffix")).strip().lower() != 'y': return None
    counter = 1
    while True:
        new_name = f"{base_name}_{counter}"
        if new_name not in current_content: return new_name
        counter += 1

def is_task_still_active(node, target_task_name):
    return any(name.lower() == target_task_name.lower() for name, _, _ in collect_all_tasks(node))

def deploy_project_template(current_content, tpl_type, proj_name):
    custom_tpls = load_json_file(TEMPLATES_FILE, {})
    if tpl_type in custom_tpls:
        cloned = copy.deepcopy(custom_tpls[tpl_type])
        def refresh_ts(node):
            for item in node.get("__content__", {}).values():
                item["created_at"] = time.time()
                if item.get("__type__") == "task": item["status"] = "создано"; item["importance"] = item.get("base_importance", 5)
                elif item.get("__type__") == "folder": refresh_ts(item)
        refresh_ts(cloned); current_content[proj_name] = cloned; return True
    now_ts = time.time()
    if tpl_type in ["учёба", "учеба", "study"]:
        current_content[proj_name] = {"__type__": "folder", "__content__": {
            "Конспекты": {"__type__": "note", "text": "- [ ] Выписать определения\n- [ ] Сделать шпаргалку", "created_at": now_ts},
            "Изучить теорию": {"__type__": "task", "importance": 8, "base_importance": 8, "description": "Прочитать параграфы", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 45, "created_at": now_ts},
            "Решить практику": {"__type__": "task", "importance": 10, "base_importance": 10, "description": "Прорешать билеты", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 60, "depends_on": "Изучить теорию", "created_at": now_ts}
        }}; return True
    elif tpl_type in ["проект", "project"]:
        current_content[proj_name] = {"__type__": "folder", "__content__": {
            "Дизайн-документ": {"__type__": "note", "text": "- [ ] Описать механику\n- [ ] Список ассетов", "created_at": now_ts},
            "Собрать прототип": {"__type__": "task", "importance": 12, "base_importance": 12, "description": "Базовый каркас", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 90, "created_at": now_ts},
            "Тестирование": {"__type__": "task", "importance": 9, "base_importance": 9, "description": "Проверить сценарии", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 40, "depends_on": "Собрать прототип", "created_at": now_ts}
        }}; return True
    return False
def split_task_into_subtasks(current_content, task_name, parts_count):
    if task_name not in current_content or current_content[task_name].get("__type__") != "task":
        return False
    orig = current_content.pop(task_name)
    total_est = orig.get("est_minutes", 60)
    part_est = max(5, total_est // parts_count)
    prev_sub_name = None
    for i in range(1, parts_count + 1):
        sub_name = f"{task_name} (Часть {i}/{parts_count})"
        sub_task = copy.deepcopy(orig)
        sub_task["est_minutes"] = part_est
        sub_task["created_at"] = time.time()
        if prev_sub_name:
            sub_task["depends_on"] = prev_sub_name
        current_content[sub_name] = sub_task
        prev_sub_name = sub_name
    return True

def start_focus_timer(duration_str, unit_str="мин", stats=None, target_task_name=None, current_content=None, data_tree=None, archive_list=None):
    if not duration_str.isdigit():
        print(t("timer_err_number")); return
    duration = int(duration_str)
    units = {"сек": 1, "sec": 1, "мин": 60, "min": 60, "час": 3600, "hour": 3600}
    total_seconds = duration * units.get(unit_str.lower(), 60)
    if target_task_name:
        print(f"🎯 Фокус на задаче: [{target_task_name}]")
    print(f"{t('timer_started')} {duration} {unit_str}. {t('timer_dont_disturb')}")
    start_ts = time.time()
    completed_full = False
    try:
        for remaining in range(total_seconds, 0, -1):
            mins, secs = divmod(remaining, 60)
            print(f"⏱ {t('timer_left')}: {mins:02d}:{secs:02d}", end="\r")
            time.sleep(1)
        print(t("timer_done")); completed_full = True
    except KeyboardInterrupt:
        print(t("timer_stopped"))

    elapsed = total_seconds if completed_full else int(time.time() - start_ts)
    if stats is not None and elapsed > 0:
        stats["focus_sessions"] += 1; stats["focus_durations"].append(elapsed); log_activity_time(stats); save_stats(stats)

    if target_task_name and current_content and target_task_name in current_content:
        t_obj = current_content[target_task_name]
        t_obj["focused_seconds"] = t_obj.get("focused_seconds", 0) + elapsed
        save_data(data_tree)
        if completed_full:
            ans = input(f"❓ Задача '{target_task_name}' выполнена? Перенести в Архив? (y/n): ").strip().lower()
            if ans == "y":
                record_undo(data_tree)
                t_obj["closed_at"] = datetime.now().strftime("%H:%M %d.%m.%Y")
                archive_list.append({"name": target_task_name, "data": copy.deepcopy(t_obj)}); save_archive(archive_list)
                del current_content[target_task_name]
                stats["tasks_resolved"] += 1; stats["files_deleted"] += 1; save_stats(stats); save_data(data_tree)
                print(t("success_resolved"))

def main():
    load_config()
    global data
    data = load_data()
    stats = load_stats()
    archive = load_archive()
    aliases = load_aliases()
    send_ping_to_pc(silent=False)
    threading.Thread(target=mobile_heartbeat_loop, daemon=True).start()
    
    if HAS_DOCTOR:
        if doctor.run_full_health_check(data, auto_fix=True):
            save_data(data)

    if config["lang"] == "en": translate_default_folders(data, "en")
    path_history = [(t("main_menu"), data)]
    
    print('\nℹ️  Switch to English: \\english | Русский: \\русский')
    print(f"ℹ️  Сервер ПК: {config['server_ip']}:{SYNC_PORT} (изменить: \\сервер IP)")
    print(f"ℹ️  {t('welcome')}")

    while True:
        update_deadline_importance(data)
        SEARCH_TELEPORT_CACHE.clear()
        build_teleport_cache(data)
        
        current_name, current_folder = path_history[-1]
        current_content = current_folder["__content__"]
        
        if len(path_history) == 1:
            current_name = t("main_menu")
            path_history = [(current_name, data)]
            
        print(f"\n{t('current_location')} {current_name}")
        display_content(current_content)
            
        raw_user_input = input(t("input_prompt")).strip()
        if not raw_user_input: continue

        if raw_user_input.startswith("="):
            print(safe_math_eval(raw_user_input[1:].strip()))
            continue

        # Если пользователь сменил символ команды (например, на точку '.'), подменяем его на '\'
        cur_pref = config.get("cmd_prefix", "\\")
        if cur_pref != "\\" and raw_user_input.startswith(cur_pref):
            raw_user_input = "\\" + raw_user_input[len(cur_pref):]

        user_input = raw_user_input
        for short_cmd, full_cmd in sorted(aliases.items(), key=lambda x: len(x[0]), reverse=True):
            if raw_user_input == short_cmd or raw_user_input.startswith(short_cmd + " "):
                user_input = raw_user_input.replace(short_cmd, full_cmd, 1); break

        user_input = resolve_numeric_shortcuts(user_input)
        user_input_lower = user_input.lower()
        
        if user_input_lower in ["\\выйти", "\\exit"]:
            print(t("exit_msg")); break
        elif user_input_lower == "\\русский":
            if config["lang"] != "ru": config["lang"] = "ru"; translate_default_folders(data, "ru"); save_config(); save_data(data); print(t("lang_switched"))
            continue
        elif user_input_lower == "\\english":
            if config["lang"] != "en": config["lang"] = "en"; translate_default_folders(data, "en"); save_config(); save_data(data); print(t("lang_switched"))
            continue
        elif user_input_lower in ['обратно', 'back']:
            if len(path_history) > 1: path_history.pop(); print(t("go_back_msg"))
            else: print(t("exit_msg")); break

        elif user_input_lower.startswith("\\сервер ") or user_input_lower.startswith("\\server "):
            prefix_len = len("\\сервер ") if user_input_lower.startswith("\\сервер ") else len("\\server ")
            new_ip = user_input[prefix_len:].strip()
            if new_ip:
                config["server_ip"] = new_ip
                save_config()
                print(f"🌐 IP-адрес сервера ноутбука сохранён: {new_ip}:{SYNC_PORT}")
            else:
                print("❌ Укажите IP-адрес, например: \\сервер 192.168.1.45")

        elif user_input_lower.startswith("\\префикс ") or user_input_lower.startswith("\\prefix "):
            prefix_len = len("\\префикс ") if user_input_lower.startswith("\\префикс ") else len("\\prefix ")
            new_p = user_input[prefix_len:].strip()
            if len(new_p) == 1 and new_p not in ["=", '"', "'"]:
                config["cmd_prefix"] = new_p
                save_config()
                print(f"⌨️ Символ команд изменён на '{new_p}'! Теперь пишите, например: {new_p}пуш или {new_p}команды")
            else:
                print("❌ Укажите ровно 1 символ (например: \\префикс . или \\префикс /)")

        elif user_input_lower.startswith("\\привязать ") or user_input_lower.startswith("\\pair "):
            prefix_len = len("\\привязать ") if user_input_lower.startswith("\\привязать ") else len("\\pair ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2:
                print("❌ Формат: .привязать \"Имя телефона\" [PIN-код из окна Ангела]"); continue
            pair_with_pc(parts[0], parts[1])

        elif user_input_lower in ["\\пуш", "\\push"]:
            push_to_pc(data, stats, archive)

        elif user_input_lower in ["\\пулл", "\\pull"]:
            pulled = pull_from_pc(data)
            if pulled:
                record_undo(data)
                data = pulled
                save_data(data)
                path_history = [(t("main_menu"), data)]

        elif user_input_lower in ["\\обновить код", "\\update"]:
            update_code_ota()

        elif user_input_lower in ["\\пинг", "\\ping"]:
            send_ping_to_pc(silent=False)

        elif user_input_lower in ["\\команды", "\\commands"]: print_help()
        elif user_input_lower in ["\\гайд", "\\guide"]: print_guide()
        elif user_input_lower in ["\\туннель", "\\zen"]: run_tunnel_vision(data, stats, archive)
        elif user_input_lower in ["\\план на день", "\\today"]: generate_daily_plan(data)
        elif user_input_lower in ["\\статистика", "\\stats"]: print_full_statistics(stats, data)
        elif user_input_lower in ["\\матрица приоритетов", "\\eisenhower"]: show_eisenhower_matrix(data)
        elif user_input_lower in ["\\матрица", "\\habits"]: show_habit_matrix(stats)
        elif user_input_lower in ["\\спринт", "\\sprint"]: run_weekly_sprint(data, archive)
        elif user_input_lower in ["\\итоги дня", "\\review"]: run_evening_review(data, archive)

        elif user_input_lower.startswith("\\календарь") or user_input_lower.startswith("\\calendar"):
            args = user_input.split()
            show_ascii_calendar(data, int(args[1]) if (len(args) > 1 and args[1].isdigit()) else None)

        elif user_input_lower.startswith("\\расписание") or user_input_lower.startswith("\\schedule"):
            args = user_input.split()
            generate_time_blocking_schedule(data, args[1] if len(args) > 1 else None)

        elif user_input_lower.startswith("\\алиас ") or user_input_lower.startswith("\\alias "):
            prefix_len = len("\\алиас ") if user_input_lower.startswith("\\алиас ") else len("\\alias ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2: print(t("err_task_args")); continue
            short_k = parts[0] if parts[0].startswith("\\") else "\\" + parts[0]
            aliases[short_k] = " ".join(parts[1:]); save_aliases(aliases)
            print(f"{t('alias_ok')} ({short_k} ➔ {aliases[short_k]})")

        elif user_input_lower in ["\\архив", "\\archive"]:
            print("\n🗄️ АРХИВ ЗАКРЫТЫХ ЗАДАЧ:")
            print("="*45)
            if not archive: print(f"  {t('archive_empty')}")
            else:
                for i, entry in enumerate(archive, 1):
                    d_info = entry["data"]
                    print(f"  [{i}] ✅ {entry['name']} ({d_info.get('closed_at', '—')})")
            print("="*45)

        elif user_input_lower.startswith("\\восстановить ") or user_input_lower.startswith("\\restore "):
            prefix_len = len("\\восстановить ") if user_input_lower.startswith("\\восстановить ") else len("\\restore ")
            target_n = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip()
            found_idx = next((i for i, e in enumerate(archive) if e["name"].lower() == target_n.lower()), -1)
            if found_idx != -1:
                record_undo(data); restored_entry = archive.pop(found_idx)
                r_data = restored_entry["data"]; r_data["status"] = "создано"; r_data["created_at"] = time.time()
                current_content[restored_entry["name"]] = r_data
                save_archive(archive); save_data(data); print(t("restore_ok"))
            else: print(t("err_not_found"))

        elif user_input_lower in ["\\отменить", "\\undo"]:
            if UNDO_STACK:
                data = UNDO_STACK.pop(); save_data(data); path_history = [(t("main_menu"), data)]; print(t("undo_ok"))
            else: print(t("undo_empty"))

        elif user_input_lower in ["\\проверить базу", "\\health"]:
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            doctor.run_full_health_check(data, auto_fix=False)

        elif user_input_lower in ["\\лечить базу", "\\repair"]:
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            record_undo(data)
            if doctor.run_full_health_check(data, auto_fix=True): save_data(data); print("✅ База вылечена!")
            else: UNDO_STACK.pop(); print("✨ Проблем не обнаружено.")

        elif user_input_lower in ["\\пересобрать все", "\\rebuild all"]:
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            record_undo(data)
            if doctor.rebuild_all_from_history(data): save_data(data); print("✅ Все задачи пересобраны!")
            else: UNDO_STACK.pop()

        elif user_input_lower.startswith("\\лечить ") or user_input_lower.startswith("\\heal "):
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            prefix_len = len("\\лечить ") if user_input_lower.startswith("\\лечить ") else len("\\heal ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2 or parts[-1] not in ["1", "2", "3", "4"]: print("❌ Формат: \\лечить \"имя\" [1-4]"); continue
            record_undo(data)
            if doctor.targeted_repair(data, " ".join(parts[:-1]).strip(), parts[-1]): save_data(data)
            else: UNDO_STACK.pop()

        elif user_input_lower in ["\\разобрать текст", "\\parse text"]:
            if not HAS_NLP: print("❌ Модуль context_engine.py не найден."); continue
            print("\n🧠 Введите текст для разбора (пустая строка — завершить):")
            lines_buf = []
            while True:
                l = input()
                if not l.strip(): break
                lines_buf.append(l)
            raw_speech = "\n".join(lines_buf).strip()
            if raw_speech:
                record_undo(data); nlp.process_natural_language(raw_speech, data, stats); save_stats(stats); save_data(data)

        elif user_input_lower.startswith("\\задачи") or user_input_lower.startswith("\\tasks"):
            args = user_input.split(maxsplit=1)
            target_node = data; scope_title = t("main_menu")
            if len(args) > 1:
                folder_param = " ".join(parse_args_smart(args[1].strip())).strip()
                found_node = find_folder_node(data, folder_param)
                if found_node: target_node = found_node; scope_title = folder_param
                else: print(t("err_not_found")); continue
            all_tasks = collect_all_tasks(target_node)
            print(f"\n📋 {t('task_list_scope')} [{scope_title}]:")
            if not all_tasks: print(f"  {t('no_tasks')}")
            else:
                ip_tasks = [x for x in all_tasks if x[1].get("status") == "в процессе"]
                other_tasks = [x for x in all_tasks if x[1].get("status") != "в процессе"]
                if ip_tasks:
                    print(f" ── {t('tasks_in_progress')}")
                    for name, td, path in sorted(ip_tasks, key=lambda x: x[1]["importance"], reverse=True):
                        print(f"  🔥 {name} [В:{td['importance']}] ({path})")
                if other_tasks:
                    print(f" ── {t('tasks_title')}")
                    for name, td, path in sorted(other_tasks, key=lambda x: x[1]["importance"], reverse=True):
                        print(f"  ✅ {name} [В:{td['importance']}] ({path})")
            print("="*42)

        elif user_input_lower.startswith("\\дерево") or user_input_lower.startswith("\\tree"):
            args = user_input.split()
            tree_target = data; version_title = t("current_version"); tree_stat_key = "Текущая"
            if len(args) > 1 and args[1].isdigit():
                slot = int(args[1])
                if 1 <= slot <= 10:
                    b_file = os.path.join(BACKUP_DIR, f"backup_{slot}.json")
                    if os.path.exists(b_file):
                        with open(b_file, "r", encoding="utf-8") as f: tree_target = json.load(f)
                        version_title = f"{t('backup_version_title')} #{slot}"; tree_stat_key = f"Слот #{slot}"
                    else: print(t("err_not_found")); continue
                else: print(t("err_backup_slots")); continue
            stats["trees_viewed"] += 1; stats["tree_targets_usage"][tree_stat_key] = stats["tree_targets_usage"].get(tree_stat_key, 0) + 1
            save_stats(stats); print(f"\n🌳 {t('tree_title')} [{version_title}]:\n📂 {t('main_menu')}")
            render_tree(tree_target, prefix=" "); print("="*42)

        elif user_input_lower.startswith("\\сохранить") or user_input_lower.startswith("\\save"):
            args = user_input.split()
            if len(args) < 2: print(t("err_backup_format")); continue
            slot_str = args[-1]
            if not slot_str.isdigit() or not (1 <= int(slot_str) <= 10): print(t("err_backup_slots")); continue
            slot = int(slot_str); backup_source = data
            if len(args) > 2:
                found_node = find_folder_node(data, " ".join(parse_args_smart(" ".join(args[1:-1]))).strip())
                if found_node: backup_source = found_node
                else: print(t("err_not_found")); continue
            with open(os.path.join(BACKUP_DIR, f"backup_{slot}.json"), "w", encoding="utf-8") as f: json.dump(backup_source, f, ensure_ascii=False, indent=4)
            stats["backups_saved"] += 1; s_key = f"Слот #{slot}"; stats["backup_slots_usage"][s_key] = stats["backup_slots_usage"].get(s_key, 0) + 1
            save_stats(stats); print(f"{t('backup_saved_ok')} #{slot}!")

        elif user_input_lower.startswith("\\запустить") or user_input_lower.startswith("\\run"):
            args = user_input.split()
            if len(args) < 2 or not args[1].isdigit(): print(t("err_run_format")); continue
            slot = int(args[1])
            if not (1 <= slot <= 10): print(t("err_backup_slots")); continue
            b_file = os.path.join(BACKUP_DIR, f"backup_{slot}.json")
            if not os.path.exists(b_file): print(t("err_not_found")); continue
            record_undo(data); current_state_copy = copy.deepcopy(data)
            with open(b_file, "r", encoding="utf-8") as f: data = json.load(f)
            with open(b_file, "w", encoding="utf-8") as f: json.dump(current_state_copy, f, ensure_ascii=False, indent=4)
            save_data(data); stats["backups_run"] += 1; s_key = f"Слот #{slot}"; stats["backup_slots_usage"][s_key] = stats["backup_slots_usage"].get(s_key, 0) + 1
            save_stats(stats); path_history = [(t("main_menu"), data)]; print(f"{t('backup_activated')} #{slot}.")

        elif user_input.startswith("\\глобальный поиск ") or user_input.startswith("\\global search "):
            prefix_len = len("\\глобальный поиск ") if user_input.startswith("\\глобальный поиск ") else len("\\global search ")
            query_raw = user_input[prefix_len:].strip(); is_tag = False
            if (query_raw.startswith('"') and query_raw.endswith('"')) or (query_raw.startswith("'") and query_raw.endswith("'")):
                is_tag = True; query_raw = query_raw[1:-1].strip()
            stats["searches_count"] += 1; stats["search_queries"][query_raw.lower()] = stats["search_queries"].get(query_raw.lower(), 0) + 1
            save_stats(stats); print(f"\n{t('search_title')} '{query_raw}':")
            search_results = smart_search(data, query_raw, is_tag=is_tag)
            if not search_results: print(f"  {t('search_empty')}")
            else:
                for res_type, t_name, t_data, t_path in search_results:
                    if res_type == "task":
                        status_key = "status_in_progress" if t_data.get("status") == "в процессе" else "status_created"
                        print(f" ✅ {t_name} [В:{t_data['importance']}] [{t(status_key)}] ({t_path})")
                    elif res_type == "folder": print(f" 📂 {t_name} ({t_path})")
                    elif res_type == "note": print(f" 📝 {t_name} ({t_path})")
            print("="*42)

        elif user_input.startswith("\\телепорт ") or user_input.startswith("\\teleport "):
            prefix_len = len("\\телепорт ") if user_input.startswith("\\телепорт ") else len("\\teleport ")
            target_name = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip().lower()
            if target_name in SEARCH_TELEPORT_CACHE:
                target_path_steps = SEARCH_TELEPORT_CACHE[target_name]
                new_history = [(t("main_menu"), data)]; active_node = data; path_valid = True
                for step in target_path_steps:
                    folder_c = active_node.get("__content__", {})
                    if step in folder_c and folder_c[step].get("__type__") == "folder":
                        active_node = folder_c[step]; new_history.append((step, active_node))
                    else: path_valid = False; break
                if path_valid:
                    path_history = new_history; stats["teleports_count"] += 1
                    stats["teleport_targets"][target_name] = stats["teleport_targets"].get(target_name, 0) + 1
                    save_stats(stats); print("✨ OK!")
                else: print(t("err_not_found"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\фокус ") or user_input.startswith("\\focus "):
            prefix_len = len("\\фокус ") if user_input.startswith("\\фокус ") else len("\\focus ")
            params = parse_args_smart(user_input[prefix_len:].strip())
            if not params: start_focus_timer("25", "мин" if config["lang"] == "ru" else "min", stats)
            elif params[0] in current_content and current_content[params[0]].get("__type__") == "task":
                start_focus_timer(params[1] if len(params) > 1 else "25", params[2] if len(params) > 2 else ("мин" if config["lang"] == "ru" else "min"), stats, params[0], current_content, data, archive)
            else: start_focus_timer(params[0], params[1] if len(params) > 1 else ("мин" if config["lang"] == "ru" else "min"), stats)

        elif user_input.startswith("\\процесс ") or user_input.startswith("\\process "):
            prefix_len = len("\\процесс ") if user_input.startswith("\\процесс ") else len("\\process ")
            t_name = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                dep = current_content[t_name].get("depends_on")
                if dep and is_task_still_active(data, dep): print(f"{t('dep_blocked')} [{dep}]"); continue
                record_undo(data); current_content[t_name]["status"] = "в процессе"; current_content[t_name]["started_at"] = time.time()
                save_data(data); print("⚙️ OK!")
            else: print(t("err_not_found"))

        elif user_input.startswith("\\завершить ") or user_input.startswith("\\complete "):
            prefix_len = len("\\завершить ") if user_input.startswith("\\завершить ") else len("\\complete ")
            t_name = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                record_undo(data)
                if current_content[t_name].get("started_at"):
                    stats["in_progress_durations"].append(time.time() - current_content[t_name]["started_at"])
                    del current_content[t_name]["started_at"]; save_stats(stats)
                current_content[t_name]["status"] = "создано"; save_data(data); print("🔄 OK!")
            else: print(t("err_not_found"))
        elif user_input.startswith("\\решено ") or user_input.startswith("\\resolved "):
            prefix_len = len("\\решено ") if user_input.startswith("\\решено ") else len("\\resolved ")
            t_name = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                if current_content[t_name].get("status") == "в процессе": print(t("err_in_progress_delete"))
                else:
                    record_undo(data); t_item = current_content[t_name]; created_ts = t_item.get("created_at", time.time())
                    stats["tasks_resolved"] += 1; stats["files_deleted"] += 1; stats["task_durations"].append(time.time() - created_ts); log_activity_time(stats)
                    arch_copy = copy.deepcopy(t_item); arch_copy["closed_at"] = datetime.now().strftime("%H:%M %d.%m.%Y")
                    archive.append({"name": t_name, "data": arch_copy}); save_archive(archive)
                    rep_days = t_item.get("repeat_days", 0)
                    if rep_days > 0:
                        stats.setdefault("habit_history", {}).setdefault(t_name, []).append(datetime.now().strftime("%Y-%m-%d"))
                        new_task = copy.deepcopy(t_item); new_task["created_at"] = time.time(); new_task["importance"] = new_task["base_importance"]
                        if new_task.get("deadline"):
                            try:
                                year_p = new_task["deadline"].split(".")[-1]
                                msk = "%H.%M %d.%m.%y" if len(year_p) == 2 else "%H.%M %d.%m.%Y"
                                new_task["deadline"] = (datetime.strptime(new_task["deadline"], msk) + timedelta(days=rep_days)).strftime("%H.%M %d.%m.%Y")
                            except Exception: pass
                        current_content[t_name] = new_task; stats["tasks_created"] += 1; stats["files_created"] += 1
                        print(f"{t('repeat_recreated')} {t_name}")
                    else: del current_content[t_name]; print(t("success_resolved"))
                    save_stats(stats); save_data(data)
            else: print(t("err_not_found"))

        elif user_input.startswith("\\разбить ") or user_input.startswith("\\split "):
            prefix_len = len("\\разбить ") if user_input.startswith("\\разбить ") else len("\\split ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2 or not parts[-1].isdigit(): print(t("err_task_args")); continue
            cnt = int(parts[-1]); t_name = " ".join(parts[:-1]).strip()
            if cnt < 2 or cnt > 15: print("❌ Укажите от 2 до 15 частей."); continue
            record_undo(data)
            if split_task_into_subtasks(current_content, t_name, cnt):
                stats["tasks_created"] += (cnt - 1); stats["files_created"] += (cnt - 1); save_stats(stats); save_data(data)
                print(f"✂️ Задача разбита на {cnt} этапов!")
            else: UNDO_STACK.pop(); print(t("err_not_found"))

        elif user_input.startswith("\\править ") or user_input.startswith("\\edit "):
            prefix_len = len("\\править ") if user_input.startswith("\\править ") else len("\\edit ")
            n_name = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip()
            if n_name in current_content and current_content[n_name]["__type__"] == "note":
                edit_note_lines_interactive(n_name, current_content[n_name], data)
            else: print(t("err_not_found"))

        elif user_input.startswith("\\оценка ") or user_input.startswith("\\estimate "):
            prefix_len = len("\\оценка ") if user_input.startswith("\\оценка ") else len("\\estimate ")
            raw_p = parse_args_smart(user_input[prefix_len:].strip())
            if len(raw_p) < 2 or not raw_p[-1].isdigit(): print(t("err_task_args")); continue
            mins_val = int(raw_p[-1]); t_name = " ".join(raw_p[:-1]).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                record_undo(data); current_content[t_name]["est_minutes"] = mins_val
                log_object_command(current_content[t_name], user_input); save_data(data); print(f"{t('est_ok')} {mins_val}")
            else: print(t("err_not_found"))

        elif user_input.startswith("\\требует ") or user_input.startswith("\\requires "):
            prefix_len = len("\\требует ") if user_input.startswith("\\требует ") else len("\\requires ")
            raw_text = user_input[prefix_len:].strip(); sep = " от " if " от " in raw_text else " from "
            if sep not in raw_text: print(t("err_task_args")); continue
            raw_a, raw_b = raw_text.split(sep, 1)
            task_a = " ".join(parse_args_smart(raw_a)).strip(); task_b = " ".join(parse_args_smart(raw_b)).strip()
            if task_a in current_content and current_content[task_a]["__type__"] == "task":
                record_undo(data); current_content[task_a]["depends_on"] = task_b
                log_object_command(current_content[task_a], user_input); save_data(data); print(t("dep_ok"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\повтор ") or user_input.startswith("\\repeat "):
            prefix_len = len("\\повтор ") if user_input.startswith("\\повтор ") else len("\\repeat ")
            raw_params = parse_args_smart(user_input[prefix_len:].strip())
            if len(raw_params) < 2 or not raw_params[-1].isdigit(): print(t("err_task_args")); continue
            days_val = int(raw_params[-1]); t_name = " ".join(raw_params[:-1]).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                record_undo(data); current_content[t_name]["repeat_days"] = days_val
                log_object_command(current_content[t_name], user_input); save_data(data); print(f"{t('repeat_ok')} {days_val}")
            else: print(t("err_not_found"))
        elif user_input.startswith("\\зашифровать ") or user_input.startswith("\\encrypt "):
            prefix_len = len("\\зашифровать ") if user_input.startswith("\\зашифровать ") else len("\\encrypt ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2: print(t("err_task_args")); continue
            pwd = parts[-1]; n_name = " ".join(parts[:-1]).strip()
            if n_name in current_content and current_content[n_name]["__type__"] == "note":
                if current_content[n_name].get("encrypted"): print(t("already_enc")); continue
                record_undo(data); current_content[n_name]["text"] = xor_cipher(current_content[n_name].get("text", ""), pwd)
                current_content[n_name]["encrypted"] = True; save_data(data); print(t("encrypt_ok"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\расшифровать ") or user_input.startswith("\\decrypt "):
            prefix_len = len("\\расшифровать ") if user_input.startswith("\\расшифровать ") else len("\\decrypt ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2: print(t("err_task_args")); continue
            pwd = parts[-1]; n_name = " ".join(parts[:-1]).strip()
            if n_name in current_content and current_content[n_name]["__type__"] == "note":
                if not current_content[n_name].get("encrypted"): print(t("not_enc")); continue
                dec = xor_decipher(current_content[n_name].get("text", ""), pwd)
                if dec is None: print(t("wrong_pass")); continue
                record_undo(data); current_content[n_name]["text"] = dec; current_content[n_name]["encrypted"] = False; save_data(data); print(t("decrypt_ok"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\фильтр ") or user_input.startswith("\\filter "):
            prefix_len = len("\\фильтр ") if user_input.startswith("\\фильтр ") else len("\\filter ")
            raw_text = user_input[prefix_len:].strip()
            record_undo(data); matched_keys = []; now = datetime.now()
            for name, item in list(current_content.items()):
                if item.get("__type__") != "task": continue
                if "просрочено" in raw_text or "overdue" in raw_text:
                    if item.get("deadline"):
                        try:
                            yp = item["deadline"].split(".")[-1]
                            msk = "%H.%M %d.%m.%y" if len(yp) == 2 else "%H.%M %d.%m.%Y"
                            if now > datetime.strptime(item["deadline"], msk): matched_keys.append(name)
                        except Exception: pass
                elif "важность <" in raw_text or "importance <" in raw_text:
                    try:
                        if item.get("importance", 0) < int(raw_text.split("<")[1].split()[0]): matched_keys.append(name)
                    except Exception: pass
                elif "важность >" in raw_text or "importance >" in raw_text:
                    try:
                        if item.get("importance", 0) > int(raw_text.split(">")[1].split()[0]): matched_keys.append(name)
                    except Exception: pass
            if not matched_keys: print(t("search_empty")); UNDO_STACK.pop(); continue
            if raw_text.endswith("удалить") or raw_text.endswith("delete"):
                for k in matched_keys:
                    if current_content[k].get("status") != "в процессе": del current_content[k]; stats["files_deleted"] += 1
                save_stats(stats); save_data(data); print(f"🗑️ Удалено: {len(matched_keys)}")
            elif " в " in raw_text or " to " in raw_text:
                sep = " в " if " в " in raw_text else " to "
                target_f = find_folder_node(data, " ".join(parse_args_smart(raw_text.split(sep)[-1])).strip())
                if target_f:
                    for k in matched_keys: target_f["__content__"][k] = current_content.pop(k); stats["moves_count"] += 1
                    save_stats(stats); save_data(data); print(f"📦 Перенесено: {len(matched_keys)}")
                else: print(t("err_not_found")); UNDO_STACK.pop()
            else: print(t("err_task_args")); UNDO_STACK.pop()

        elif user_input.startswith("\\изменить важность ") or user_input.startswith("\\change importance "):
            prefix_len = len("\\изменить важность ") if user_input.startswith("\\изменить важность ") else len("\\change importance ")
            raw_params = parse_args_smart(user_input[prefix_len:].strip())
            if len(raw_params) < 2 or not raw_params[-1].isdigit(): print(t("err_task_args")); continue
            new_imp = int(raw_params[-1]); t_name = " ".join(raw_params[:-1]).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                record_undo(data); current_content[t_name]["base_importance"] = new_imp; current_content[t_name]["importance"] = new_imp
                log_object_command(current_content[t_name], user_input); save_data(data); print(t("success_importance"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\изменить описание ") or user_input.startswith("\\change description "):
            prefix_len = len("\\изменить описание ") if user_input.startswith("\\изменить описание ") else len("\\change description ")
            raw_params = parse_args_smart(user_input[prefix_len:].strip())
            if len(raw_params) < 2: print(t("err_task_args")); continue
            t_name = raw_params[0]; new_desc = " ".join(raw_params[1:]).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                record_undo(data); current_content[t_name]["description"] = new_desc
                log_object_command(current_content[t_name], user_input); save_data(data); print(t("success_description"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\изменить название ") or user_input.startswith("\\change name "):
            prefix_len = len("\\изменить название ") if user_input.startswith("\\изменить название ") else len("\\change name ")
            raw_params = parse_args_smart(user_input[prefix_len:].strip())
            if len(raw_params) < 2: print(t("err_task_args")); continue
            old_name, new_name = raw_params[0].strip(), " ".join(raw_params[1:]).strip()
            if old_name in current_content:
                if not new_name or new_name in current_content or new_name.lower() in ["обратно", "back"]: print(t("err_duplicate")); continue
                record_undo(data); current_content[new_name] = current_content.pop(old_name)
                log_object_command(current_content[new_name], user_input); save_data(data); print(t("success_rename"))
            else: print(t("err_not_found"))
        elif user_input.startswith("\\написать ") or user_input.startswith("\\write "):
            prefix_len = len("\\написать ") if user_input.startswith("\\написать ") else len("\\write ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if not parts: print(t("err_empty_name")); continue
            note_name = parts[0].strip(); note_text = " ".join(parts[1:]).strip() if len(parts) > 1 else ""
            u_name = generate_unique_name(current_content, note_name)
            if u_name:
                record_undo(data); current_content[u_name] = {"__type__": "note", "text": note_text, "created_at": time.time(), "raw_command": user_input}
                log_object_command(current_content[u_name], user_input); stats["notes_created"] += 1; stats["files_created"] += 1; save_stats(stats); save_data(data); print(t("success_note"))

        elif user_input.startswith("\\дописать ") or user_input.startswith("\\append "):
            prefix_len = len("\\дописать ") if user_input.startswith("\\дописать ") else len("\\append ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2: print(t("err_empty_name")); continue
            note_name = parts[0].strip(); add_text = " ".join(parts[1:]).strip()
            if note_name in current_content and current_content[note_name]["__type__"] == "note":
                if current_content[note_name].get("encrypted"): print(t("already_enc")); continue
                record_undo(data)
                if "- [ ]" in add_text or "- [x]" in add_text: stats["checks_created"] += 1; save_stats(stats)
                old_t = current_content[note_name].get("text", "")
                current_content[note_name]["text"] = (old_t + "\n" + add_text) if old_t else add_text
                log_object_command(current_content[note_name], user_input); save_data(data); print(t("success_append"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\связать ") or user_input.startswith("\\link "):
            prefix_len = len("\\связать ") if user_input.startswith("\\связать ") else len("\\link ")
            raw_text = user_input[prefix_len:].strip(); sep = " с " if " с " in raw_text else " with "
            if sep not in raw_text: print(t("err_task_args")); continue
            raw_t, raw_n = raw_text.split(sep, 1)
            t_name = " ".join(parse_args_smart(raw_t)).strip(); n_name = " ".join(parse_args_smart(raw_n)).strip()
            t_node = next((r[2] for r in smart_search(data, t_name) if r[0] == "task" and r[1].lower() == t_name.lower()), None)
            if t_node:
                record_undo(data); t_node["linked_note"] = n_name; log_object_command(t_node, user_input)
                stats["links_created"] += 1; save_stats(stats); save_data(data); print(t("success_link"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\чек ") or user_input.startswith("\\check "):
            prefix_len = len("\\чек ") if user_input.startswith("\\чек ") else len("\\check ")
            raw_text = parse_args_smart(user_input[prefix_len:].strip())
            if len(raw_text) < 2 or not raw_text[-1].isdigit(): print(t("err_task_args")); continue
            idx = int(raw_text[-1]) - 1; n_name = " ".join(raw_text[:-1]).strip()
            if n_name in current_content and current_content[n_name]["__type__"] == "note":
                if current_content[n_name].get("encrypted"): print(t("already_enc")); continue
                lines = current_content[n_name].get("text", "").split("\n")
                if 0 <= idx < len(lines):
                    record_undo(data)
                    if "- [ ]" in lines[idx]: lines[idx] = lines[idx].replace("- [ ]", "- [x]"); stats["checks_completed"] += 1; save_stats(stats)
                    elif "- [x]" in lines[idx]: lines[idx] = lines[idx].replace("- [x]", "- [ ]")
                    current_content[n_name]["text"] = "\n".join(lines); log_object_command(current_content[n_name], user_input)
                    save_data(data); print("☑️ OK!")
                else: print(t("err_not_found"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\инбокс ") or user_input.startswith("\\inbox "):
            prefix_len = len("\\инбокс ") if user_input.startswith("\\инбокс ") else len("\\inbox ")
            inbox_t = user_input[prefix_len:].strip()
            if not inbox_t: print(t("err_empty_name")); continue
            notes_n = find_folder_node(data, "заметки") or find_folder_node(data, "notes")
            if notes_n:
                record_undo(data); ts = datetime.now().strftime("%H.%M_%d.%m.%y")
                notes_n["__content__"][f"thought_{ts}"] = {"__type__": "note", "text": inbox_t, "created_at": time.time(), "raw_command": user_input}
                log_object_command(notes_n["__content__"][f"thought_{ts}"], user_input)
                stats["inboxes_created"] += 1; stats["notes_created"] += 1; stats["files_created"] += 1
                save_stats(stats); save_data(data); print(t("success_inbox"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\перенести ") or user_input.startswith("\\move "):
            prefix_len = len("\\перенести ") if user_input.startswith("\\перенести ") else len("\\move ")
            raw_text = user_input[prefix_len:].strip(); sep = " в " if " в " in raw_text else " to "
            if sep not in raw_text: print(t("err_move_format")); continue
            raw_obj, raw_dest = raw_text.split(sep, 1)
            obj_n = " ".join(parse_args_smart(raw_obj)).strip()
            target_f = find_folder_node(data, " ".join(parse_args_smart(raw_dest)).strip())
            if not target_f: print(t("err_not_found")); continue
            record_undo(data); moved = find_and_remove_node(data, obj_n)
            if not moved: print(t("err_not_found")); UNDO_STACK.pop(); continue
            target_f["__content__"][obj_n] = moved; stats["moves_count"] += 1; save_stats(stats); save_data(data); print(t("success_move"))

        elif user_input.startswith("\\дедлайн ") or user_input.startswith("\\deadline "):
            prefix_len = len("\\дедлайн ") if user_input.startswith("\\дедлайн ") else len("\\deadline ")
            raw_p = parse_args_smart(user_input[prefix_len:].strip())
            date_start_idx = next((i for i, tok in enumerate(raw_p) if "." in tok and len(tok.split(".")) in [2, 3]), -1)
            if date_start_idx <= 0: print(t("err_deadline_args")); continue
            t_name = " ".join(raw_p[:date_start_idx]).strip(); date_tokens = raw_p[date_start_idx:]
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                dl_str, boost_val, _ = doctor.extract_date_and_boost(date_tokens) if HAS_DOCTOR else (None, 0, "")
                if dl_str:
                    record_undo(data)
                    if current_content[t_name].get("deadline"): stats.setdefault("deadline_postpones", {})[t_name] = stats.get("deadline_postpones", {}).get(t_name, 0) + 1
                    current_content[t_name]["deadline"] = dl_str; current_content[t_name]["importance_boost_rate"] = boost_val
                    log_object_command(current_content[t_name], user_input); save_stats(stats); save_data(data); print("⏰ OK!")
                else: print(t("err_deadline_format"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\шаблон ") or user_input.startswith("\\template "):
            prefix_len = len("\\шаблон ") if user_input.startswith("\\шаблон ") else len("\\template ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2: print(t("err_task_args")); continue
            u_name = generate_unique_name(current_content, " ".join(parts[1:]).strip())
            if u_name:
                record_undo(data)
                if deploy_project_template(current_content, parts[0].lower(), u_name): stats["files_created"] += 4; save_stats(stats); save_data(data); print(t("template_ok"))
                else: print(t("err_not_found")); UNDO_STACK.pop()

        elif user_input.startswith("\\создать шаблон ") or user_input.startswith("\\create template "):
            prefix_len = len("\\создать шаблон ") if user_input.startswith("\\создать шаблон ") else len("\\create template ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2: print("❌ Формат: \\создать шаблон \"папка\" \"шаблон\""); continue
            src_folder_name = parts[0].strip(); new_tpl_name = " ".join(parts[1:]).strip().lower()
            src_node = current_content.get(src_folder_name) if (src_folder_name in current_content and current_content[src_folder_name].get("__type__") == "folder") else find_folder_node(data, src_folder_name)
            if not src_node: print(t("err_not_found")); continue
            custom_tpls = load_json_file(TEMPLATES_FILE, {}); custom_tpls[new_tpl_name] = copy.deepcopy(src_node)
            save_json_file(TEMPLATES_FILE, custom_tpls); print(f"🏗️ Шаблон '{new_tpl_name}' сохранён!")

        elif user_input.startswith("\\создать ") or user_input.startswith("\\create "):
            is_ru = user_input.startswith("\\создать "); prefix_len = len("\\создать ") if is_ru else len("\\create ")
            remains = user_input[prefix_len:].strip(); remains_lower = remains.lower(); is_task_cmd = False; task_prefix_len = 0
            for prefix in ["задачу ", "задача ", "task "]:
                if remains_lower.startswith(prefix): is_task_cmd = True; task_prefix_len = len(prefix); break
            if is_task_cmd:
                raw_params = parse_args_smart(remains[task_prefix_len:].strip())
                if len(raw_params) < 2: print(t("err_task_args")); continue
                importance_idx = next((idx for idx, part in enumerate(raw_params) if part.isdigit()), -1)
                if importance_idx <= 0: print(t("err_importance_int")); continue
                task_name = " ".join(raw_params[:importance_idx]).strip(); base_importance = int(raw_params[importance_idx]); rest_params = raw_params[importance_idx + 1:]
                if HAS_DOCTOR: deadline_str, boost_rate, description = doctor.extract_date_and_boost(rest_params)
                else: deadline_str, boost_rate, description = None, 0, " ".join(rest_params)
                unique_name = generate_unique_name(current_content, task_name)
                if unique_name:
                    record_undo(data)
                    current_content[unique_name] = {
                        "__type__": "task", "importance": base_importance, "base_importance": base_importance,
                        "description": description, "deadline": deadline_str, "importance_boost_rate": boost_rate,
                        "status": "создано", "created_at": time.time(), "raw_command": user_input
                    }
                    log_object_command(current_content[unique_name], user_input)
                    if deadline_str:
                        try:
                            dl_dt = datetime.strptime(deadline_str, "%H.%M %d.%m.%Y")
                            if (dl_dt - datetime.now()).total_seconds() > 0: stats["deadline_durations"].append((dl_dt - datetime.now()).total_seconds())
                        except Exception: pass
                    stats["tasks_created"] += 1; stats["files_created"] += 1; save_stats(stats); save_data(data); print(t("success_task"))
            else:
                folder_name = " ".join(parse_args_smart(remains)).strip()
                if not folder_name: print(t("err_empty_name")); continue
                unique_name = generate_unique_name(current_content, folder_name)
                if unique_name:
                    record_undo(data); current_content[unique_name] = {"__type__": "folder", "__content__": {}, "raw_command": user_input}
                    stats["files_created"] += 1; save_stats(stats); save_data(data); print(t("success_folder"))

        elif user_input.startswith("\\удалить ") or user_input.startswith("\\delete "):
            prefix_len = len("\\удалить ") if user_input.startswith("\\удалить ") else len("\\delete ")
            targets = parse_comma_list(user_input[prefix_len:].strip())
            if not targets: print(t("err_empty_name")); continue
            record_undo(data); deleted_count = 0
            for obj_n in targets:
                if obj_n in current_content:
                    if current_content[obj_n].get("__type__") == "task" and current_content[obj_n].get("status") == "в процессе": print(f"❌ [{obj_n}]: {t('err_in_progress_delete')}")
                    else: del current_content[obj_n]; stats["files_deleted"] += 1; deleted_count += 1
                else: print(f"❌ [{obj_n}]: {t('err_not_found')}")
            if deleted_count > 0: save_stats(stats); save_data(data); print(f"🗑️ Удалено: {deleted_count}")
            else: UNDO_STACK.pop()

        elif user_input in current_content:
            obj_type = current_content[user_input]["__type__"]
            if obj_type == "folder": path_history.append((user_input, current_content[user_input])); print("➡️ ...")
            elif obj_type == "note": read_note_interactive(user_input, current_content[user_input], current_content)
        else: print(t("err_unknown"))

if __name__ == "__main__":
    main()