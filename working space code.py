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
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import filedialog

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

APP_DIR = "C:\\MyOrganizer_Data" if os.name == "nt" else os.path.join(os.path.expanduser("~"), ".my_organizer")
if not os.path.exists(APP_DIR):
    os.makedirs(APP_DIR)

DOWNLOADS_DIR = os.path.join(os.path.expanduser("~"), "Downloads")

DB_FILE = os.path.join(APP_DIR, "organizer_data.json")
CONFIG_FILE = os.path.join(APP_DIR, "organizer_config.json")
STATS_FILE = os.path.join(APP_DIR, "organizer_stats.json")
ARCHIVE_FILE = os.path.join(APP_DIR, "organizer_archive.json")
ALIASES_FILE = os.path.join(APP_DIR, "organizer_aliases.json")
SANDBOX_FILE = os.path.join(APP_DIR, "mobile_sandbox.json")
PRE_MOBILE_FILE = os.path.join(APP_DIR, "pre_mobile_pc_backup.json")
BACKUP_DIR = os.path.join(APP_DIR, "organizer_backups")
TEMPLATES_FILE = os.path.join(APP_DIR, "organizer_templates.json")

if not os.path.exists(BACKUP_DIR):
    os.makedirs(BACKUP_DIR)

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
    "habit_history": {},          # {"имя_задачи": ["2026-12-28", ...]}
    "deadline_postpones": {},     # {"имя_задачи": количество_переносов}
    "distraction_seconds": 0      # Время в играх/соцсетях во время фокуса
}

LOCALIZATION = {
    "ru": {
        "main_menu": "Главное меню",
        "empty_folder": "[Раздел пуст]",
        "folders_title": "Папки:",
        "tasks_in_progress": "Задачи В ПРОЦЕССЕ (Самый высокий приоритет):",
        "tasks_title": "Остальные задачи (сортировка по важности):",
        "notes_title": "Заметки и конспекты:",
        "importance_label": "Важность",
        "description_label": "Описание",
        "deadline_label": "До дедлайна",
        "status_label": "Статус",
        "welcome": "Органайзер Ultimate. Наберите \\команды или \\гайд.",
        "current_location": "Вы находитесь в:",
        "input_prompt": "Введите команду или имя: ",
        "go_back_msg": "⬅️ Возвращаемся назад...",
        "exit_msg": "👋 Выход из программы. Хорошего дня!",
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
        "help_title": "\n📜 СПИСОК ДОСТУПНЫХ КОМАНД:",
        "overdue": "🛑 ПРОСРОЧЕНО!",
        "task_list_scope": "Сводный список задач для",
        "no_tasks": "[Задач нет]",
        "tree_title": "Структурное дерево",
        "current_version": "Текущая рабочая версия",
        "backup_version_title": "Сохранение бэкапа",
        "err_backup_slots": "❌ Номер слота должен быть от 1 до 10.",
        "err_backup_format": "❌ \\сохранить [номер слота]",
        "err_run_format": "❌ \\запустить [номер слота]",
        "backup_saved_ok": "💾 Успешно сохранено в ячейку бэкапа",
        "backup_activated": "🔄 Бэкап успешно запущен! Прошлая версия перемещена в ячейку",
        "err_in_progress_delete": "❌ Ошибка: Нельзя удалить задачу, которая сейчас в процессе!",
        "err_move_format": "❌ \\перенести \"имя\" в \"папка\"",
        "err_deadline_args": "❌ Ошибка формата дедлайна",
        "timer_started": "⏳ Таймер фокуса запущен на",
        "timer_dont_disturb": "Ангел-хранитель следит за фокусом!",
        "timer_left": "Осталось",
        "timer_done": "\n🎉 Время вышло! Отличная работа!",
        "timer_stopped": "\n⏹️ Таймер остановлен.",
        "timer_err_number": "❌ Ошибка: Укажите корректное число времени.",
        "status_created": "создано",
        "status_in_progress": "в процессе",
        "stats_path_msg": f"📁 Системная папка данных: {APP_DIR}",
        "undo_ok": "↩️ Последнее изменение успешно отменено!",
        "undo_empty": "⚠️ Нечего отменять (история изменений пуста).",
        "dep_blocked": "🔒 Ошибка: Задача заблокирована! Сначала решите:",
        "dep_ok": "⛓️ Зависимость успешно установлена!",
        "repeat_ok": "🔁 Для задачи настроено повторение (дней):",
        "repeat_recreated": "🔁 Регулярная задача автоматически пересоздана на новый срок:",
        "export_ok": "📤 Файл успешно экспортирован в Загрузки:",
        "import_ok": "📥 Файл успешно импортирован и установлен как рабочая база!",
        "import_cancel": "⚠️ Импорт отменен пользователем.",
        "today_title": "📅 УМНЫЙ ПЛАН НА СЕГОДНЯ (В процессе + ближайшие 48 часов):",
        "est_ok": "⏱️ Оценка трудозатрат установлена (минут):",
        "encrypt_ok": "🔐 Объект успешно зашифрован паролем!",
        "decrypt_ok": "🔓 Объект успешно расшифрован!",
        "wrong_pass": "❌ Неверный пароль! Доступ запрещён.",
        "already_enc": "⚠️ Этот объект уже зашифрован.",
        "not_enc": "⚠️ Этот объект не зашифрован.",
        "template_ok": "🏗️ Шаблон проекта успешно развёрнут!",
        "alias_ok": "⚡ Быстрое сокращение (алиас) сохранено!",
        "archive_empty": "🗄️ Архив закрытых задач пока пуст.",
        "restore_ok": "♻️ Задача восстановлена из архива в текущую папку!",
        "file_linked": "📎 Реальный файл ПК прикреплён к задаче!",
        "mobile_reverted": "💻 Мобильные изменения отменены! Возвращена ваша исходная версия с ПК."
    },
    "en": {
        "main_menu": "Main menu",
        "empty_folder": "[Folder is empty]",
        "folders_title": "Folders:",
        "tasks_in_progress": "Tasks IN PROGRESS (Highest priority):",
        "tasks_title": "Other tasks (sorted by importance):",
        "notes_title": "Notes & Articles:",
        "importance_label": "Importance",
        "description_label": "Description",
        "deadline_label": "Time left",
        "status_label": "Status",
        "welcome": "Organizer Ultimate. Type \\commands or \\guide.",
        "current_location": "You are in:",
        "input_prompt": "Enter command or name: ",
        "go_back_msg": "⬅️ Going back...",
        "exit_msg": "👋 Exiting program. Have a great day!",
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
        "help_title": "\n📜 LIST OF AVAILABLE COMMANDS:",
        "overdue": "🛑 OVERDUE!",
        "task_list_scope": "Summary task list for",
        "no_tasks": "[No tasks found]",
        "tree_title": "Structure tree",
        "current_version": "Current working version",
        "backup_version_title": "Backup Save",
        "err_backup_slots": "❌ Slot number must be between 1 and 10.",
        "err_backup_format": "❌ \\save [slot number]",
        "err_run_format": "❌ \\run [slot number]",
        "backup_saved_ok": "💾 Successfully saved to backup slot",
        "backup_activated": "🔄 Backup activated! Previous version moved to slot",
        "err_in_progress_delete": "❌ Error: Cannot delete a task that is in progress!",
        "err_move_format": "❌ \\move \"name\" to \"folder\"",
        "err_deadline_args": "❌ Invalid deadline format",
        "timer_started": "⏳ Focus timer started for",
        "timer_dont_disturb": "Guardian Angel is watching your focus!",
        "timer_left": "Time left",
        "timer_done": "\n🎉 Time is up! Great job!",
        "timer_stopped": "\n⏹️ Timer stopped.",
        "timer_err_number": "❌ Error: Please specify a correct number for time.",
        "status_created": "created",
        "status_in_progress": "in progress",
        "stats_path_msg": f"📁 System data folder: {APP_DIR}",
        "undo_ok": "↩️ Last action successfully undone!",
        "undo_empty": "⚠️ Nothing to undo (history is empty).",
        "dep_blocked": "🔒 Error: Task is blocked! Complete this first:",
        "dep_ok": "⛓️ Dependency successfully set!",
        "repeat_ok": "🔁 Task repeat interval set (days):",
        "repeat_recreated": "🔁 Recurring task automatically recreated for next date:",
        "export_ok": "📤 File successfully exported to Downloads:",
        "import_ok": "📥 File successfully imported and loaded!",
        "import_cancel": "⚠️ Import canceled by user.",
        "today_title": "📅 SMART PLAN FOR TODAY (In progress + next 48 hours):",
        "est_ok": "⏱️ Time estimate set (minutes):",
        "encrypt_ok": "🔐 Object encrypted with password!",
        "decrypt_ok": "🔓 Object decrypted successfully!",
        "wrong_pass": "❌ Incorrect password! Access denied.",
        "already_enc": "⚠️ This object is already encrypted.",
        "not_enc": "⚠️ This object is not encrypted.",
        "template_ok": "🏗️ Project template deployed successfully!",
        "alias_ok": "⚡ Command alias saved!",
        "archive_empty": "🗄️ Closed tasks archive is currently empty.",
        "restore_ok": "♻️ Task restored from archive into current folder!",
        "file_linked": "📎 Local PC file attached to task!",
        "mobile_reverted": "💻 Mobile changes reverted! Restored your original PC version."
    }
}

config = {"lang": "ru"}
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
    """Записывает любую мутирующую команду в хронологический журнал задачи или заметки."""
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

def get_clipboard_text():
    try:
        root = tk.Tk()
        root.withdraw()
        text = root.clipboard_get()
        root.destroy()
        return text
    except Exception:
        return ""

def safe_math_eval(expr):
    """Безопасный калькулятор для выражений вида = 45 * 3 + 120"""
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
    page_size = 20
    total_pages = max(1, (len(lines) + page_size - 1) // page_size)
    current_page = 0

    # Поиск [[wiki-ссылок]] внутри текста заметки
    wiki_links = re.findall(r'\[\[(.*?)\]\]', raw_text)

    while True:
        start_idx = current_page * page_size
        end_idx = start_idx + page_size
        print("\n" + "=== 📄 " + f" {note_name} (Стр. {current_page + 1}/{total_pages}) " + " ===")
        for i, line in enumerate(lines[start_idx:end_idx], start=start_idx + 1):
            print(f"[{i}] {line}")
        print("=" * 45)
        
        if wiki_links:
            print(f"🔗 Связанные заметки (Wiki): {', '.join(wiki_links)}")
            
        if total_pages == 1 and not wiki_links:
            break
            
        nav = input("[n] след. | [p] пред. | [f слово] поиск | [w имя] перейти по ссылке | [Enter] выход: ").strip()
        nav_low = nav.lower()
        if nav_low == "n" and current_page < total_pages - 1:
            current_page += 1
        elif nav_low == "p" and current_page > 0:
            current_page -= 1
        elif nav_low.startswith("f "):
            q = nav[2:].strip().lower()
            matches = [f"[{idx}] {l}" for idx, l in enumerate(lines, 1) if q in l.lower()]
            print(f"🔍 Найдено совпадений ({len(matches)}):")
            for m in matches:
                print("  " + m)
            input("Нажмите Enter, чтобы продолжить...")
        elif nav_low.startswith("w ") and current_content is not None:
            target_w = nav[2:].strip()
            if target_w in current_content and current_content[target_w].get("__type__") == "note":
                read_note_interactive(target_w, current_content[target_w], current_content)
                break
            else:
                print(t("err_not_found"))
        else:
            break

def edit_note_lines_interactive(note_name, note_item, data_tree):
    """Построчный редактор заметок (\править)"""
    if note_item.get("encrypted"):
        print(t("already_enc"))
        return
    record_undo(data_tree)
    while True:
        lines = note_item.get("text", "").split("\n")
        print(f"\n✏️ РЕДАКТОР ЗАМЕТКИ: [{note_name}]")
        for i, l in enumerate(lines, 1):
            print(f"  [{i}] {l}")
        print("-" * 40)
        cmd = input("Действие: [e N текст] заменить | [d N] удалить | [i N текст] вставить | [q] выход: ").strip()
        if cmd.lower() == "q" or not cmd:
            break
        parts = cmd.split(maxsplit=2)
        action = parts[0].lower()
        if len(parts) >= 2 and parts[1].isdigit():
            idx = int(parts[1]) - 1
            if action == "d" and 0 <= idx < len(lines):
                lines.pop(idx)
                note_item["text"] = "\n".join(lines)
                save_data(data_tree)
            elif action == "e" and len(parts) == 3 and 0 <= idx < len(lines):
                lines[idx] = parts[2]
                note_item["text"] = "\n".join(lines)
                save_data(data_tree)
            elif action == "i" and len(parts) == 3 and 0 <= idx <= len(lines):
                lines.insert(idx, parts[2])
                note_item["text"] = "\n".join(lines)
                save_data(data_tree)
            else:
                print("❌ Неверный номер строки или формат.")
        else:
            print("❌ Неверный формат команды редактора.")
            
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
            except Exception:
                pass

    cal_matrix = calendar.monthcalendar(year, month)
    month_names = ["", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
    print(f"\n📅 КАЛЕНДАРЬ ДЕДЛАЙНОВ: {month_names[month]} {year}")
    print("="*42)
    print("  Пн    Вт    Ср    Чт    Пт    Сб    Вс")
    for week in cal_matrix:
        row_str = ""
        for day in week:
            if day == 0:
                row_str += "      "
            else:
                cnt = day_counts.get(day, 0)
                if cnt >= 3:
                    row_str += f"!{day:02d}!  "
                elif cnt > 0:
                    row_str += f"[{day:02d}]  "
                else:
                    row_str += f" {day:02d}   "
        print(row_str)
    print("-" * 42)
    print("Легенда: [ДД] — есть дедлайны | !ДД! — завал (3+ задачи)")
    print("="*42)

def show_habit_matrix(stats):
    print("\n🟩 МАТРИЦА РЕГУЛЯРНОСТИ ПРИВЫЧЕК (Последние 14 дней):")
    print("="*55)
    habits = stats.get("habit_history", {})
    if not habits:
        print("  Пока нет данных по регулярным задачам (используйте \\повтор).")
        print("="*55)
        return
    today = datetime.now().date()
    dates_14 = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, -1, -1)]
    for h_name, done_dates in habits.items():
        done_set = set(done_dates)
        grid = "".join(["🟩" if d in done_set else "⬜" for d in dates_14])
        print(f"  {h_name[:18]:<18} | {grid}")
    print("="*55)

def show_eisenhower_matrix(data_tree):
    all_t = collect_all_tasks(data_tree)
    now = datetime.now()
    q1, q2, q3, q4 = [], [], [], []
    
    for name, t_data, path in all_t:
        imp = t_data.get("importance", 0)
        is_important = imp >= 8
        is_urgent = False
        if t_data.get("deadline"):
            try:
                yp = t_data["deadline"].split(".")[-1]
                msk = "%H.%M %d.%m.%y" if len(yp) == 2 else "%H.%M %d.%m.%Y"
                dt = datetime.strptime(t_data["deadline"], msk)
                if (dt - now).total_seconds() <= 172800:
                    is_urgent = True
            except Exception:
                pass
        if t_data.get("status") == "в процессе":
            is_urgent = True

        label = f"{name} [В:{imp}]"
        if is_important and is_urgent: q1.append(label)
        elif is_important and not is_urgent: q2.append(label)
        elif not is_important and is_urgent: q3.append(label)
        else: q4.append(label)

    print("\n🧭 МАТРИЦА ЭЙЗЕНХАУЭРА (АВТО-РАСПРЕДЕЛЕНИЕ):")
    print("="*60)
    print(f"🔥 1. СРОЧНО И ВАЖНО (Делать немедленно): {', '.join(q1) if q1 else 'Пусто'}")
    print(f"🎯 2. НЕ СРОЧНО, НО ВАЖНО (Запланировать): {', '.join(q2) if q2 else 'Пусто'}")
    print(f"⚡ 3. СРОЧНО, НО НЕ ВАЖНО (Быстро закрыть): {', '.join(q3) if q3 else 'Пусто'}")
    print(f"🗑️ 4. НЕ СРОЧНО И НЕ ВАЖНО (Отложить/Удалить): {', '.join(q4) if q4 else 'Пусто'}")
    print("="*60)

def get_extremes(usage_dict):
    if not usage_dict:
        return ("—", "—")
    most_common = max(usage_dict.items(), key=lambda x: x[1])
    least_common = min(usage_dict.items(), key=lambda x: x[1])
    return (f"{most_common[0]} ({most_common[1]} раз)", f"{least_common[0]} ({least_common[1]} раз)")

def draw_ascii_charts(stats):
    print("\n📈 ГРАФИК ПРОДУКТИВНОСТИ ПО ДНЯМ НЕДЕЛИ:")
    days_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    w_act = stats.get("weekday_activity", {})
    max_w = max(w_act.values()) if w_act and max(w_act.values()) > 0 else 1
    for i, d_name in enumerate(days_names):
        val = w_act.get(str(i), 0)
        bar_len = int((val / max_w) * 20)
        bar = "█" * bar_len + "░" * (20 - bar_len)
        print(f"  {d_name} | {bar} ({val})")

    print("\n⏰ ПИКОВЫЕ ЧАСЫ АКТИВНОСТИ:")
    h_act = stats.get("hourly_activity", {})
    max_h = max(h_act.values()) if h_act and max(h_act.values()) > 0 else 1
    for h in range(0, 24, 3):
        block_sum = sum(h_act.get(str(x), 0) for x in range(h, h+3))
        bar_len = int((block_sum / (max_h * 3)) * 20) if max_h > 0 else 0
        bar = "█" * bar_len + "░" * (20 - bar_len)
        print(f"  {h:02d}:00-{h+2:02d}:59 | {bar} ({block_sum})")

def print_full_statistics(stats, data_tree):
    all_t = collect_all_tasks(data_tree)
    active_ip = sum(1 for _, item, _ in all_t if item.get("status") == "в процессе")
    active_wait = sum(1 for _, item, _ in all_t if item.get("status") != "в процессе")
    
    avg_t = sum(stats["task_durations"]) / len(stats["task_durations"]) if stats["task_durations"] else 0
    avg_ip = sum(stats["in_progress_durations"]) / len(stats["in_progress_durations"]) if stats["in_progress_durations"] else 0
    avg_dl = sum(stats["deadline_durations"]) / len(stats["deadline_durations"]) if stats["deadline_durations"] else 0
    avg_f = sum(stats["focus_durations"]) / len(stats["focus_durations"]) if stats["focus_durations"] else 0
    
    existing_bk = len([f for f in os.listdir(BACKUP_DIR) if f.endswith(".json")])
    avg_saves = round((stats["backups_saved"] + stats["backups_run"]) / 2, 1)

    freq_tp, rare_tp = get_extremes(stats["teleport_targets"])
    freq_srch, rare_srch = get_extremes(stats["search_queries"])
    freq_bk, rare_bk = get_extremes(stats["backup_slots_usage"])
    freq_tr, rare_tr = get_extremes(stats["tree_targets_usage"])

    print("\n" + "📊" + "="*20 + " ПОЛНАЯ АНАЛИТИКА СИСТЕМЫ " + "="*20)
    print(t("stats_path_msg"))
    print("-" * 66)
    print(f"📌 ЗАДАЧИ И ВЫПОЛНЕНИЕ:")
    print(f"  • Создано задач: {stats['tasks_created']} | Решено: {stats['tasks_resolved']}")
    print(f"  • Активных задач: {len(all_t)} (В процессе: {active_ip} | Ожидают: {active_wait})")
    print(f"  • Среднее общее время задачи: {format_seconds(avg_t)}")
    print(f"  • Среднее время активной работы: {format_seconds(avg_ip)}")
    print(f"  • Средний запас времени дедлайна: {format_seconds(avg_dl)}")
    
    print(f"\n📝 БАЗА ЗНАНИЙ И ФАЙЛЫ:")
    print(f"  • Заметок: {stats['notes_created']} | Инбоксов: {stats['inboxes_created']} | Связок: {stats['links_created']}")
    print(f"  • Чек-боксов создано: {stats['checks_created']} | Выполнено: {stats['checks_completed']}")
    print(f"  • Создано объектов: {stats['files_created']} | Удалено: {stats['files_deleted']} | Перенесено: {stats['moves_count']}")

    print(f"\n⏱️ ФОКУС, АНГЕЛ-ХРАНИТЕЛЬ И НАВИГАЦИЯ:")
    print(f"  • Сессий фокуса: {stats['focus_sessions']} (Среднее: {format_seconds(avg_f)})")
    print(f"  • Время отвлечения (Steam/Игры во время фокуса): {format_seconds(stats.get('distraction_seconds', 0))}")
    print(f"  • Телепортаций: {stats['teleports_count']} (Частый: {freq_tp} | Редкий: {rare_tp})")
    print(f"  • Глобальных поисков: {stats['searches_count']} (Частый: {freq_srch} | Редкий: {rare_srch})")

    print(f"\n💾 БЭКАПЫ И ДЕРЕВЬЯ:")
    print(f"  • Слотов на диске: {existing_bk}/10 | Сохранено: {stats['backups_saved']} | Запущено: {stats['backups_run']} (Среднее: {avg_saves})")
    print(f"  • Слоты бэкапов (Частый: {freq_bk} | Редкий: {rare_bk})")
    print(f"  • Просмотров деревьев: {stats['trees_viewed']} (Частое: {freq_tr} | Редкое: {rare_tr})")
    
    # Детектор хронических висяков
    postpones = stats.get("deadline_postpones", {})
    chronic = [f"{k} ({v} раз)" for k, v in postpones.items() if v >= 3]
    if chronic:
        print(f"\n⚠️ ДЕТЕКТОР ХРОНИЧЕСКИХ ВИСЯКОВ (Переносились 3+ раз):")
        print(f"  • {', '.join(chronic)}")
        
    draw_ascii_charts(stats)
    print("="*66)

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
                    penalty = (overdue_hours + 1) * 10
                    item["importance"] = item["base_importance"] + penalty
                else:
                    total_duration = (dl_time - created_time).total_seconds()
                    elapsed_duration = (now - created_time).total_seconds()
                    if total_duration > 0 and elapsed_duration > 0:
                        percent_passed = (elapsed_duration / total_duration) * 100
                        steps_passed = int(percent_passed // 10)
                        if steps_passed > 0 and item.get("importance_boost_rate", 0) > 0:
                            item["importance"] = item["base_importance"] + (steps_passed * item["importance_boost_rate"])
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
    
def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f: config["lang"] = json.load(f).get("lang", "ru")
        except Exception: config["lang"] = "ru"

def save_config():
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f: json.dump(config, f, ensure_ascii=False, indent=4)
    except Exception: pass

def print_help():
    print(t("help_title"))
    if config["lang"] == "ru":
        print("  • [Имя папки / заметки] — открыть папку или прочитать заметку")
        print("  • обратно — вернуться на уровень назад (или выйти из Главного меню)")
        print("  • = [выражение] — встроенный калькулятор (пример: = 45 * 3 + 120)")
        print("  • \\команды — этот список команд")
        print("  • \\гайд — подробная энциклопедия по каждой команде")
        print("  • \\русский — переключить интерфейс на русский язык")
        print("  • \\english — переключить интерфейс на английский язык")
        print("  • \\выйти — завершить работу программы")
        print("  • \\создать \"имя\" — создать новую папку")
        print("  • \\создать задачу \"имя\" [важность] [дата] [буст] \"описание\" — создать задачу")
        print("  • \\создать шаблон \"имя папки\" \"имя шаблона\" — сохранить папку как шаблон")
        print("  • \\шаблон \"имя шаблона\" \"новое имя\" — развернуть шаблон (есть 'учёба' и 'проект')")
        print("  • \\разбить \"имя задачи\" [частей] — разделить задачу на цепочку подзадач")
        print("  • \\удалить \"имя 1\", \"имя 2\" — удалить объекты через запятую")
        print("  • \\перенести \"имя\" в \"папка\" — переместить объект в другую папку")
        print("  • \\фильтр [условие] [действие] — массовое удаление или перенос задач")
        print("  • \\процесс \"имя\" — перевести задачу в активную работу")
        print("  • \\завершить \"имя\" — поставить выполнение задачи на паузу")
        print("  • \\решено \"имя\" — закрыть задачу и перенести в Архив")
        print("  • \\дедлайн \"имя\" [время дата] [буст] — установить или перенести срок")
        print("  • \\оценка \"имя\" [минут] — задать примерное время на выполнение")
        print("  • \\требует \"Задача А\" от \"Задача Б\" — заблокировать А до решения Б")
        print("  • \\повтор \"имя\" [дней] — сделать задачу регулярной")
        print("  • \\изменить важность \"имя\" [число] — изменить приоритет задачи")
        print("  • \\изменить описание \"имя\" \"текст\" — изменить описание задачи")
        print("  • \\изменить название \"старое\" \"новое\" — переименовать объект")
        print("  • \\файл \"имя задачи\" — прикрепить реальный файл с диска ПК")
        print("  • \\открыть файл \"имя задачи\" — запустить прикреплённый файл Windows")
        print("  • \\написать \"имя\" \"текст\" — создать текстовую заметку")
        print("  • \\дописать \"имя\" \"текст\" — добавить строку в конец заметки")
        print("  • \\править \"имя\" — запустить построчный редактор заметки")
        print("  • \\чек \"имя заметки\" [номер строки] — переключить галочку [ ] / [x]")
        print("  • \\связать \"задача\" с \"заметка\" — прикрепить конспект к задаче")
        print("  • \\инбокс [текст] — быстро сохранить мысль в папку заметок")
        print("  • \\зашифровать \"имя заметки\" [пароль] — зашифровать текст заметки")
        print("  • \\расшифровать \"имя заметки\" [пароль] — снять пароль с заметки")
        print("  • \\разобрать текст — запустить NLP-анализатор для разбора речи")
        print("  • \\из буфера — разобрать скопированный текст из буфера обмена")
        print("  • \\туннель — режим фокусировки (только 1 главная задача на экране)")
        print("  • \\план на день — список срочных задач с подсчётом часов")
        print("  • \\расписание [ЧЧ.ММ] — автоматический почасовой график (Time-blocking)")
        print("  • \\календарь [месяц 1-12] — визуальная сетка дедлайнов на месяц")
        print("  • \\матрица приоритетов — раскладка дел по Матрице Эйзенхауэра")
        print("  • \\матрица — трекер регулярности привычек за последние 14 дней")
        print("  • \\спринт — мастер недельного планирования")
        print("  • \\итоги дня — мастер вечерней рефлексии с записью в дневник")
        print("  • \\статистика — подробная аналитика, графики и детектор висяков")
        print("  • \\архив — просмотр списка всех решённых задач")
        print("  • \\восстановить \"имя\" — вернуть задачу из архива в текущую папку")
        print("  • \\глобальный поиск [запрос] — поиск по всем папкам и текстам")
        print("  • \\телепорт \"имя\" — мгновенный переход в папку с найденным объектом")
        print("  • \\фокус [\"задача\"] [минуты] — запустить таймер концентрации")
        print("  • \\алиас [сокращение] \"[команда]\" — создать быстрый псевдоним")
        print("  • \\отменить — отменить последнее изменение базы данных")
        print("  • \\синхронизировать — применить изменения, присланные с телефона по Wi-Fi")
        print("  • \\откат телефона — отменить синхронизацию с телефоном и вернуть ПК-версию")
        print("  • \\сохранить [1-10] — сохранить базу в резервный слот")
        print("  • \\запустить [1-10] — загрузить базу из резервного слота")
        print("  • \\дерево [слот] — показать полную иерархию папок и задач")
        print("  • \\экспорт [слот] — выгрузить файл базы в папку Загрузки")
        print("  • \\импорт — загрузить файл базы через Проводник Windows")
        print("  • \\проверить базу — диагностика ошибок в базе данных")
        print("  • \\лечить базу — автоматическое исправление найденных ошибок")
        print("  • \\пересобрать все — реконструировать все объекты из истории команд")
        print("  • \\лечить \"имя\" [1-4] — точечное лечение конкретного объекта")
    else:
        print("  • [Folder / Note name] — open folder or read note")
        print("  • back — go back one level (or exit from Main menu)")
        print("  • = [expression] — built-in calculator (e.g., = 45 * 3 + 120)")
        print("  • \\commands — show this command list")
        print("  • \\guide — detailed encyclopedia for every command")
        print("  • \\create \"name\" — create a new folder")
        print("  • \\create task \"name\" [prio] [date] [boost] \"desc\" — create a task")
        print("  • \\create template \"folder\" \"template\" — save folder as template")
        print("  • \\template \"template\" \"new name\" — deploy template ('study', 'project')")
        print("  • \\split \"task\" [parts] — split task into chained subtasks")
        print("  • \\delete \"name 1\", \"name 2\" — delete comma-separated items")
        print("  • \\move \"name\" to \"folder\" — move object to another folder")
        print("  • \\filter [condition] [action] — batch delete or move tasks")
        print("  • \\process / \\complete / \\resolved \"name\" — manage task status")
        print("  • \\deadline \"name\" [time date] [boost] — set or update deadline")
        print("  • \\estimate \"name\" [minutes] — set estimated duration")
        print("  • \\requires \"Task A\" from \"Task B\" — block A until B is resolved")
        print("  • \\repeat \"name\" [days] — set recurring interval")
        print("  • \\change importance / description / name \"name\" [value] — edit object")
        print("  • \\file \"task\" / \\open file \"task\" — attach or launch local PC file")
        print("  • \\write / \\append / \\edit \"name\" — create, append, or line-edit note")
        print("  • \\check \"note\" [line] — toggle checkbox [ ] / [x]")
        print("  • \\link \"task\" with \"note\" — attach note to task")
        print("  • \\inbox [text] — quick save thought to notes folder")
        print("  • \\encrypt / \\decrypt \"note\" [password] — XOR+Base64 note protection")
        print("  • \\parse text / \\from clipboard — run Semantic NLP Engine")
        print("  • \\zen — tunnel vision mode (single top-priority task)")
        print("  • \\today / \\schedule [HH.MM] — daily plan and time-blocking")
        print("  • \\calendar [month] / \\eisenhower / \\habits — visual planning")
        print("  • \\sprint / \\review / \\stats — planning wizards and analytics")
        print("  • \\archive / \\restore \"name\" — view or restore resolved tasks")
        print("  • \\global search [query] / \\teleport \"name\" — search and jump")
        print("  • \\focus [\"task\"] [minutes] — start focus timer")
        print("  • \\alias [short] \"[command]\" — create command shortcut")
        print("  • \\undo — revert last database change")
        print("  • \\sync / \\revert mobile — apply or revert Wi-Fi mobile sync")
        print("  • \\save [1-10] / \\run [1-10] / \\tree [slot] — backups & hierarchy")
        print("  • \\export [slot] / \\import — export to Downloads or load via Explorer")
        print("  • \\health / \\repair / \\rebuild all / \\heal \"name\" [1-4] — Doctor")

def print_guide():
    print("\n" + "📘" + "="*20 + " ПОДРОБНАЯ ЭНЦИКЛОПЕДИЯ КОМАНД " + "="*20)
    if config["lang"] == "ru":
        print("""
1. БАЗОВЫЕ ПРАВИЛА И НАВИГАЦИЯ:
   • Кавычки: Любое имя папки, задачи или текст, состоящие из 2 и более слов, ОБЯЗАТЕЛЬНО
     берите в двойные кавычки: "моя задача", "важные дела".
   • Открытие: Введите имя папки без слэша, чтобы войти в неё. Введите имя заметки, чтобы
     открыть её для постраничного чтения (клавиши: n — след. стр., p — пред. стр.,
     f слово — поиск внутри текста, w имя — переход по [[wiki-ссылке]]).
   • обратно — шаг назад на уровень выше (из Главного меню завершает работу программы).
   • = [выражение] — встроенный калькулятор (пример: = (120 + 45) / 3).

2. СОЗДАНИЕ, ШАБЛОНЫ И РЕДАКТИРОВАНИЕ ОБЪЕКТОВ:
   • \\создать "имя" — создаёт пустую папку в текущем разделе.
   • \\создать задачу "имя" [важность] [время дата] [буст] "описание":
     - [важность]: целое число (например, 10). Чем выше число, тем выше задача в списке.
     - [время дата]: срок сдачи (формат: 19.00 29.12.26 или просто 29.12.26 — тогда время
       автоматически ставится на 23.59). Можно пропустить.
     - [буст]: число, на которое растёт важность каждые 10% прошедшего до дедлайна времени.
       При просрочке система начисляет штраф +10 к важности каждые 2 часа.
   • \\создать шаблон "имя папки" "имя шаблона" — запоминает всю структуру указанной папки
     (вложенные папки, задачи и заметки) как многоразовый шаблон.
   • \\шаблон "имя шаблона" "новое имя" — разворачивает сохранённый шаблон (также доступны
     два встроенных шаблона: "учёба" и "проект").
   • \\разбить "имя задачи" [частей] — делит крупную задачу на N этапов (от 2 до 15) и
     автоматически связывает их цепочкой зависимостей друг за другом.
   • \\изменить важность "имя" [число] / \\изменить описание "имя" "текст" /
     \\изменить название "старое" "новое" — изменение параметров существующего объекта.
   • \\перенести "имя" в "папка" — перемещает задачу или заметку в любую папку дерева.
   • \\удалить "имя 1", "имя 2" — удаляет объекты (нельзя удалить задачу со статусом 'в процессе').
   • \\фильтр [условие] [действие] — массовая обработка задач в текущей папке. Условия:
     'просрочено', 'важность < 5', 'важность > 10'. Действия: 'удалить' или 'в "папка"'.

3. ЖИЗНЕННЫЙ ЦИКЛ ЗАДАЧ И ЛОКАЛЬНЫЕ ФАЙЛЫ ПК:
   • \\процесс "имя" — переводит задачу в работу (поднимает в верх списка и включает контроль
     фокуса в модуле Ангела-хранителя).
   • \\завершить "имя" — ставит задачу на паузу и записывает затраченное время в статистику.
   • \\решено "имя" — закрывает задачу и переносит её в \\архив (откуда её можно вернуть
     командой \\восстановить "имя").
   • \\дедлайн "имя" [время дата] [буст] — ставит или переносит срок (3+ переноса фиксируются
     в статистике как 'хронический висяк').
   • \\оценка "имя" [минут] — задаёт ожидаемое время на задачу (используется в расписании).
   • \\требует "Задача А" от "Задача Б" — запрещает брать Задачу А в работу, пока не решена Б.
   • \\повтор "имя" [дней] — делает задачу регулярной: после нажатия \\решено она пересоздаётся
     со сдвигом дедлайна на указанное число дней и отмечается в трекере привычек (\\матрица).
   • \\файл "имя задачи" / \\открыть файл "имя задачи" — прикрепляет реальный файл с диска ПК
     через Проводник и запускает его в родной программе Windows.

4. ЗАМЕТКИ, ШИФРОВАНИЕ И СЕМАНТИЧЕСКИЙ NLP-АНАЛИЗАТОР:
   • \\написать "имя" "текст" / \\дописать "имя" "текст" — создание и дополнение заметок.
     Строки вида "- [ ] пункт" превращаются в интерактивные чек-листы (переключаются через
     \\чек "имя заметки" [номер строки]).
   • \\править "имя" — построчный редактор заметки (команды внутри: e N текст — заменить
     строку N, d N — удалить строку N, i N текст — вставить строку перед N, q — выход).
   • \\связать "задача" с "заметка" — прикрепляет конспект к задаче для быстрого доступа.
   • \\инбокс [текст] — мгновенно сохраняет мысль в папку 'заметки' с отметкой времени.
   • \\зашифровать "имя" [пароль] / \\расшифровать "имя" [пароль] — шифрует текст заметки
     алгоритмом XOR+Base64 (прочитать её можно только по паролю).
   • \\разобрать текст / \\из буфера — запускает локальный NLP-движок, который анализирует
     живую речь или скопированный текст, отсеивает отрицания, выделяет списки в чек-листы,
     определяет даты/приоритеты и сам раскладывает задачи и заметки по подходящим папкам.

5. ПЛАНИРОВАНИЕ, ФОКУС, СИНХРОНИЗАЦИЯ И ДОКТОР:
   • \\туннель — режим максимальной концентрации (на экране остаётся только 1 главная задача).
   • \\план на день / \\расписание [ЧЧ.ММ] — срочные дела с подсчётом часов и почасовой сеткой.
   • \\календарь [месяц 1-12] — календарь месяца с подсветкой дедлайнов [ДД] и завалов !ДД!.
   • \\матрица приоритетов / \\матрица — Матрица Эйзенхауэра и трекер привычек за 14 дней.
   • \\спринт / \\итоги дня — мастер недельного планирования и вечерний дневник рефлексии.
   • \\глобальный поиск [запрос] / \\телепорт "имя" — сквозной поиск и прыжок в нужную папку.
   • \\фокус ["задача"] [минуты] — таймер обратного отсчёта с привязкой времени к задаче.
   • \\синхронизировать / \\откат телефона — приём данных, присланных с телефона по Wi-Fi, и
     мгновенный возврат компьютерной версии при необходимости.
   • \\сохранить [1-10] / \\запустить [1-10] / \\дерево [слот] — 10 слотов ручных бэкапов.
   • \\отменить — откат последнего действия (до 20 шагов).
   • \\проверить базу / \\лечить базу / \\пересобрать все / \\лечить "имя" [1-4] — утилита
     диагностики и реконструкции объектов из их хронологического журнала команд.
""")
    else:
        print("""
1. CORE RULES & NAVIGATION:
   • Quotes: Wrap any multi-word folder, task, or text in double quotes: "my task".
   • Opening: Type a folder name to enter it. Type a note name for paginated reading
     (keys: n — next page, p — prev page, f word — in-text search, w name — follow [[wiki-link]]).
   • back — go up one level (exits program from Main menu).
   • = [expression] — built-in math calculator (e.g., = (120 + 45) / 3).

2. CREATION, TEMPLATES & EDITING:
   • \\create "name" — create a new folder.
   • \\create task "name" [prio] [time date] [boost] "desc" — create a task. Date format:
     HH.MM DD.MM.YY or DD.MM.YY. Overdue tasks gain +10 importance every 2 hours.
   • \\create template "folder" "template" — save any existing folder as a reusable template.
   • \\template "template" "new name" — deploy custom or built-in ('study', 'project') template.
   • \\split "task" [parts] — split a large task into N chained subtasks (2 to 15).
   • \\change importance / description / name "name" [value] — edit existing object properties.
   • \\move "name" to "folder" / \\delete "name 1", "name 2" — move or delete objects.
   • \\filter [condition] [action] — batch delete or move tasks ('overdue', 'importance < 5').

3. TASK WORKFLOW & LOCAL PC FILES:
   • \\process / \\complete / \\resolved "name" — start, pause, or archive a task.
   • \\deadline "name" [time date] [boost] — set or postpone deadline (3+ postpones flagged).
   • \\estimate "name" [min] / \\requires "A" from "B" / \\repeat "name" [days] — duration,
     dependencies, and recurring intervals.
   • \\file "task" / \\open file "task" — attach and launch local PC files via Windows Explorer.

4. NOTES, ENCRYPTION & SEMANTIC NLP ENGINE:
   • \\write / \\append / \\edit "name" — create, append, or line-edit notes (e N, d N, i N).
   • \\check "note" [line] — toggle "- [ ]" checklist items.
   • \\link "task" with "note" / \\inbox [text] — link notes to tasks or capture quick thoughts.
   • \\encrypt / \\decrypt "note" [password] — XOR+Base64 encryption.
   • \\parse text / \\from clipboard — run Semantic NLP Engine to parse speech/lists into
     categorized tasks and notes using TF-IDF folder routing.

5. PLANNING, SYNC & DOCTOR UTILITY:
   • \\zen / \\today / \\schedule [HH.MM] — tunnel vision mode, daily plan & time-blocking.
   • \\calendar [month] / \\eisenhower / \\habits — visual calendar, matrix & habit tracker.
   • \\sprint / \\review / \\stats / \\archive / \\restore "name" — wizards, stats & archive.
   • \\global search [query] / \\teleport "name" / \\focus ["task"] [min] — search & timer.
   • \\sync / \\revert mobile — apply or undo Wi-Fi changes pushed from mobile client.
   • \\save [1-10] / \\run [1-10] / \\tree [slot] / \\undo — backups and 20-step undo stack.
   • \\health / \\repair / \\rebuild all / \\heal "name" [1-4] — database repair & replay.
""")
    print("="*76)

def translate_default_folders(node, to_lang):
    content = node.get("__content__", {})
    mapping = {
        "en": {"дела": "tasks", "важные дела": "important tasks", "не важные дела": "unimportant tasks", "заметки": "notes", "дневник": "diary"},
        "ru": {"tasks": "дела", "important tasks": "важные дела", "unimportant tasks": "не важные дела", "notes": "notes", "diary": "дневник"}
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

def export_to_downloads(slot_str=None):
    source_file = DB_FILE
    prefix = "organizer_current"
    if slot_str and slot_str.isdigit():
        slot = int(slot_str)
        if 1 <= slot <= 10:
            b_file = os.path.join(BACKUP_DIR, f"backup_{slot}.json")
            if os.path.exists(b_file):
                source_file = b_file; prefix = f"organizer_backup_slot_{slot}"
            else: print(t("err_not_found")); return
        else: print(t("err_backup_slots")); return
    if not os.path.exists(DOWNLOADS_DIR): os.makedirs(DOWNLOADS_DIR)
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest_path = os.path.join(DOWNLOADS_DIR, f"{prefix}_{ts}.json")
    shutil.copy2(source_file, dest_path)
    print(f"{t('export_ok')} {dest_path}")

def import_from_explorer():
    root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True)
    file_path = filedialog.askopenfilename(
        initialdir=DOWNLOADS_DIR, title="Выберите файл базы органайзера (JSON)",
        filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
    )
    root.destroy()
    if not file_path: print(t("import_cancel")); return None
    try:
        with open(file_path, "r", encoding="utf-8") as f: imported_data = json.load(f)
        if "__type__" in imported_data and "__content__" in imported_data: return imported_data
        print(t("err_task_args")); return None
    except Exception: print(t("err_not_found")); return None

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
    print("="*55)
    if not plan_tasks: print(f"  {t('no_tasks')}")
    else:
        total_mins = 0
        for name, task_data, path in plan_tasks:
            icon = "🔥" if task_data.get("status") == "в процессе" else "⚡"
            est = task_data.get("est_minutes", 30); total_mins += est
            dl_info = f" | ⏰ {get_time_left(task_data.get('deadline'))}" if task_data.get("deadline") else ""
            print(f"  {icon} {name} [{t('importance_label')}: {task_data['importance']}] [~{est}м]{dl_info} ({path})")
        hours, mins = divmod(total_mins, 60)
        print("-" * 55)
        print(f"📊 Итоговая нагрузка на день: ~{hours}ч {mins}м ({len(plan_tasks)} задач)")
    print("="*55)

def generate_time_blocking_schedule(data_tree, start_time_str=None):
    plan_tasks = get_today_tasks_list(data_tree)
    if not plan_tasks: print(f"\n{t('no_tasks')}"); return
    current_dt = datetime.now()
    if start_time_str:
        try:
            parsed_t = datetime.strptime(start_time_str, "%H.%M")
            current_dt = current_dt.replace(hour=parsed_t.hour, minute=parsed_t.minute, second=0)
        except ValueError: print(t("err_deadline_format")); return
    print("\n🗓️ УМНОЕ РАСПИСАНИЕ ДНЯ (TIME-BLOCKING):")
    print("="*55)
    for idx, (name, task_data, path) in enumerate(plan_tasks, 1):
        duration = task_data.get("est_minutes", 30)
        end_dt = current_dt + timedelta(minutes=duration)
        print(f"  {current_dt.strftime('%H:%M')} - {end_dt.strftime('%H:%M')} | 🎯 {name} ({duration} мин) [{path}]")
        current_dt = end_dt + timedelta(minutes=10)
        if idx < len(plan_tasks): print(f"  {end_dt.strftime('%H:%M')} - {current_dt.strftime('%H:%M')} | ☕ Перерыв (10 мин)")
    print("="*55)

def run_tunnel_vision(data_tree, stats, archive):
    """Режим Туннельного зрения: на экране только одна главная задача"""
    while True:
        all_t = collect_all_tasks(data_tree)
        if not all_t:
            print("\n🎉 Все задачи выполнены! Туннельный режим завершён."); break
        sorted_t = sorted(all_t, key=lambda x: (x[1].get("status") == "в процессе", x[1]["importance"]), reverse=True)
        top_name, top_data, top_path = sorted_t[0]
        print("\n" + "🎯" + "="*20 + " РЕЖИМ ТУННЕЛЬНОГО ЗРЕНИЯ " + "="*20)
        print(f"Путь: {top_path}")
        print(f"ГЛАВНАЯ ЗАДАЧА: {top_name} [Важность: {top_data['importance']}]")
        if top_data.get("description"): print(f"Описание: {top_data['description']}")
        if top_data.get("deadline"): print(f"Дедлайн: {top_data['deadline']} ({get_time_left(top_data['deadline'])})")
        print("="*66)
        act = input("[1] В процесс | [2] Решено (в Архив) | [3] Фокус 25м | [0] Выйти из туннеля: ").strip()
        if act == "1":
            record_undo(data_tree); top_data["status"] = "в процессе"; top_data["started_at"] = time.time(); save_data(data_tree)
        elif act == "2":
            record_undo(data_tree)
            top_data["closed_at"] = datetime.now().strftime("%H:%M %d.%m.%Y")
            archive.append({"name": top_name, "data": copy.deepcopy(top_data)}); save_archive(archive)
            find_and_remove_node(data_tree, top_name)
            stats["tasks_resolved"] += 1; stats["files_deleted"] += 1; save_stats(stats); save_data(data_tree)
            print("🎉 Задача закрыта! Переходим к следующей...")
        elif act == "3":
            start_focus_timer("25", "мин", stats)
        else:
            break

def run_weekly_sprint(data_tree, archive):
    print("\n🏃 МАСТЕР НЕДЕЛЬНОГО СПРИНТА:")
    print("="*55)
    print(f"  • Всего закрыто задач в архиве: {len(archive)}")
    all_t = collect_all_tasks(data_tree)
    print(f"  • Текущих неразобранных задач в базе: {len(all_t)}")
    if all_t:
        print("\nТоп-5 самых важных задач на следующую неделю:")
        for i, (name, t_data, path) in enumerate(sorted(all_t, key=lambda x: x[1]["importance"], reverse=True)[:5], 1):
            print(f"  {i}. {name} [Важность: {t_data['importance']}] ({path})")
        ans = input("\nПоднять приоритет (+3) для этих Топ-5 задач на неделю? (y/n): ").strip().lower()
        if ans == "y":
            record_undo(data_tree)
            for name, t_data, _ in sorted(all_t, key=lambda x: x[1]["importance"], reverse=True)[:5]:
                t_data["base_importance"] += 3; t_data["importance"] += 3
            save_data(data_tree); print("✅ Приоритеты спринта обновлены!")
    print("="*55)

def run_evening_review(data_tree, archive):
    print("\n🌙 МАСТЕР ВЕЧЕРНЕЙ РЕФЛЕКСИИ (ИТОГИ ДНЯ):")
    q1 = input("1. Что главного удалось сделать сегодня? ").strip()
    q2 = input("2. Что мешало или отвлекало? ").strip()
    q3 = input("3. Главный фокус на завтрашний день: ").strip()
    today_str = datetime.now().strftime("%d.%m.%Y")
    diary_node = find_folder_node(data_tree, "дневник") or find_folder_node(data_tree, "diary")
    if diary_node:
        record_undo(data_tree)
        report = f"Дата: {today_str}\n- Главное за день: {q1}\n- Помехи: {q2}\n- Фокус на завтра: {q3}"
        diary_node["__content__"][f"Итоги_{today_str}"] = {"__type__": "note", "text": report, "created_at": time.time()}
        save_data(data_tree); print("📔 Отчёт сохранён в папку 'дневник'!")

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
        extra = f" [{t('importance_label')}: {item.get('importance')}]" if itype == "task" else ""
        print(prefix + connector + icon + name + extra)
        if itype == "folder":
            new_prefix = prefix + ("    " if last_item else "│   ")
            render_tree(item, new_prefix, last_item)

def smart_search(node, query, is_tag=False, current_path_list=None):
    if current_path_list is None: current_path_list = []
    results = []
    content = node.get("__content__", {})
    q = query.lower()
    for name, item in content.items():
        itype = item.get("__type__")
        path_str = " ➔ ".join(current_path_list) if current_path_list else t("main_menu")
        if itype == "task":
            match = False
            if is_tag:
                st_text = item.get("status", "создано")
                imp_text = f"важность: {item.get('importance', '')}"
                desc_text = item.get("description", "").lower()
                if q in st_text or q in imp_text or q in desc_text: match = True
            else:
                if q in name.lower() or q in item.get("description", "").lower(): match = True
            if match: results.append(("task", name, item, path_str))
        elif itype == "note":
            if not item.get("encrypted") and (q in name.lower() or q in item.get("text", "").lower()):
                results.append(("note", name, item, path_str))
            elif item.get("encrypted") and q in name.lower():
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
    if base_name.lower() in ["обратно", "back"]:
        print(t("err_back_name")); return None
    if base_name not in current_content: return base_name
    print(t("warn_exists"))
    choice = input(t("prompt_suffix")).strip().lower()
    if choice != 'y': return None
    counter = 1
    while True:
        new_name = f"{base_name}_{counter}"
        if new_name not in current_content: return new_name
        counter += 1

def is_task_still_active(node, target_task_name):
    all_t = collect_all_tasks(node)
    for name, _, _ in all_t:
        if name.lower() == target_task_name.lower():
            return True
    return False

def deploy_project_template(current_content, tpl_type, proj_name):
    # 1. Сначала проверяем пользовательские шаблоны, созданные через \создать шаблон
    custom_tpls = load_json_file(TEMPLATES_FILE, {})
    if tpl_type in custom_tpls:
        cloned = copy.deepcopy(custom_tpls[tpl_type])
        def refresh_timestamps(node):
            for item in node.get("__content__", {}).values():
                item["created_at"] = time.time()
                if item.get("__type__") == "task":
                    item["status"] = "создано"
                    item["importance"] = item.get("base_importance", 5)
                elif item.get("__type__") == "folder":
                    refresh_timestamps(item)
        refresh_timestamps(cloned)
        current_content[proj_name] = cloned
        return True

    # 2. Если своего шаблона с таким именем нет — используем встроенные
    now_ts = time.time()
    if tpl_type in ["учёба", "учеба", "study"]:
        current_content[proj_name] = {
            "__type__": "folder",
            "__content__": {
                "Конспекты и формулы": {"__type__": "note", "text": "- [ ] Выписать основные определения\n- [ ] Сделать шпаргалку", "created_at": now_ts},
                "Изучить теорию": {"__type__": "task", "importance": 8, "base_importance": 8, "description": "Прочитать параграфы", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 45, "created_at": now_ts},
                "Решить практику": {"__type__": "task", "importance": 10, "base_importance": 10, "description": "Прорешать типовые билеты", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 60, "depends_on": "Изучить теорию", "created_at": now_ts}
            }
        }
        return True
    elif tpl_type in ["проект", "project"]:
        current_content[proj_name] = {
            "__type__": "folder",
            "__content__": {
                "Дизайн-документ (ТЗ)": {"__type__": "note", "text": "- [ ] Описать главную механику\n- [ ] Составить список ассетов", "created_at": now_ts},
                "Собрать прототип": {"__type__": "task", "importance": 12, "base_importance": 12, "description": "Базовый рабочий каркас", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 90, "created_at": now_ts},
                "Тестирование и багфикс": {"__type__": "task", "importance": 9, "base_importance": 9, "description": "Проверить все сценарии", "deadline": None, "importance_boost_rate": 0, "status": "создано", "est_minutes": 40, "depends_on": "Собрать прототип", "created_at": now_ts}
            }
        }
        return True
    return False

def split_task_into_subtasks(current_content, task_name, parts_count):
    """Мастер декомпозиции (\разбить): делит задачу на N частей с цепочкой зависимостей"""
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
        print(f"🎯 Режим фокуса на задаче: [{target_task_name}]")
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

def apply_mobile_sandbox(current_data, current_stats, current_archive):
    """Проверяет песочницу mobile_sandbox.json и применяет данные с телефона."""
    if not os.path.exists(SANDBOX_FILE):
        return current_data, current_stats, current_archive, False

    save_json_file(PRE_MOBILE_FILE, current_data)
    bundle = load_json_file(SANDBOX_FILE, {})
    if "data" in bundle:
        new_data = bundle["data"]
        new_stats = bundle.get("stats", current_stats)
        new_archive = bundle.get("archive", current_archive)
        save_stats(new_stats)
        save_archive(new_archive)
    else:
        new_data = bundle
        new_stats = current_stats
        new_archive = current_archive

    save_data(new_data)
    os.remove(SANDBOX_FILE)
    return new_data, new_stats, new_archive, True

def main():
    load_config()
    global data
    data = load_data()
    stats = load_stats()
    archive = load_archive()
    aliases = load_aliases()
    
    if HAS_DOCTOR:
        if doctor.run_full_health_check(data, auto_fix=True):
            save_data(data)
            if hasattr(doctor, "write_doctor_log"):
                doctor.write_doctor_log("Автоматическое лечение при запуске основного органайзера.")

    if os.path.exists(SANDBOX_FILE):
        print("\n📱 Обнаружены новые изменения и статистика, присланные с телефона!")
        save_json_file(PRE_MOBILE_FILE, data)
        bundle = load_json_file(SANDBOX_FILE, {})
        if "data" in bundle:
            data = bundle["data"]
            if "stats" in bundle:
                stats = bundle["stats"]
                save_stats(stats)
            if "archive" in bundle:
                archive = bundle["archive"]
                save_archive(archive)
        else:
            data = bundle
        save_data(data)
        os.remove(SANDBOX_FILE)
        print("✅ Мобильная версия, архив и точные тайминги загружены! (Для возврата ПК-версии введите \\откат телефона)")

    if config["lang"] == "en": translate_default_folders(data, "en")
    path_history = [(t("main_menu"), data)]
    
    print('\nℹ️  You can switch to the English language by typing \\english')
    print('ℹ️  Вы можете переключить язык на русский, написав \\русский')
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
            print("="*55)
            if not archive: print(f"  {t('archive_empty')}")
            else:
                for i, entry in enumerate(archive, 1):
                    d_info = entry["data"]
                    print(f"  [{i}] ✅ {entry['name']} (Закрыто: {d_info.get('closed_at', '—')}) | Описание: {d_info.get('description', '')}")
            print("="*55)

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

        elif user_input_lower in ["\\синхронизировать", "\\sync"]:
            data, stats, archive, synced = apply_mobile_sandbox(data, stats, archive)
            if synced:
                path_history = [(t("main_menu"), data)]
                print("✅ Данные, архив и статистика с телефона успешно применены! (Отмена: \\откат телефона)")
            else:
                print("⚠️ Новых данных от телефона в песочнице пока нет (сначала нажмите \\пуш на телефоне).")

        elif user_input_lower in ["\\откат телефона", "\\revert mobile"]:
            if os.path.exists(PRE_MOBILE_FILE):
                record_undo(data); data = load_json_file(PRE_MOBILE_FILE, data); save_data(data)
                path_history = [(t("main_menu"), data)]; print(t("mobile_reverted"))
            else: print("⚠️ Резервная копия до синхронизации с телефоном не найдена.")

        elif user_input_lower in ["\\отменить", "\\undo"]:
            if UNDO_STACK:
                data = UNDO_STACK.pop(); save_data(data); path_history = [(t("main_menu"), data)]; print(t("undo_ok"))
            else: print(t("undo_empty"))

        elif user_input_lower in ["\\проверить базу", "\\health"]:
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            doctor.run_full_health_check(data, auto_fix=False); doctor.verify_auxiliary_files()

        elif user_input_lower in ["\\лечить базу", "\\repair"]:
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            record_undo(data); snap = doctor.create_safety_snapshot(); print(f"💾 Страховочный снимок: {snap}")
            if doctor.run_full_health_check(data, auto_fix=True): save_data(data); print("✅ База вылечена!")
            else: UNDO_STACK.pop(); print("✨ Проблем не обнаружено.")

        elif user_input_lower in ["\\пересобрать все", "\\rebuild all"]:
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            record_undo(data); doctor.create_safety_snapshot()
            if doctor.rebuild_all_from_history(data): save_data(data); print("✅ Все задачи пересобраны!")
            else: UNDO_STACK.pop()

        elif user_input_lower.startswith("\\лечить ") or user_input_lower.startswith("\\heal "):
            if not HAS_DOCTOR: print("❌ Модуль repair_and_health.py не найден."); continue
            prefix_len = len("\\лечить ") if user_input_lower.startswith("\\лечить ") else len("\\heal ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2 or parts[-1] not in ["1", "2", "3", "4"]: print("❌ Формат: \\лечить \"имя\" [1-4]"); continue
            record_undo(data); doctor.create_safety_snapshot()
            if doctor.targeted_repair(data, " ".join(parts[:-1]).strip(), parts[-1]): save_data(data)
            else: UNDO_STACK.pop()

        elif user_input_lower in ["\\разобрать текст", "\\parse text"]:
            if not HAS_NLP: print("❌ Модуль context_engine.py не найден."); continue
            print("\n🧠 Введите или вставьте текст для смыслового разбора (пустая строка — завершить):")
            lines_buf = []
            while True:
                l = input()
                if not l.strip(): break
                lines_buf.append(l)
            raw_speech = "\n".join(lines_buf).strip()
            if raw_speech:
                record_undo(data); nlp.process_natural_language(raw_speech, data, stats); save_stats(stats); save_data(data)

        elif user_input_lower in ["\\из буфера", "\\from clipboard"]:
            clip_text = get_clipboard_text().strip()
            if not clip_text: print("⚠️ Буфер обмена пуст или недоступен."); continue
            print(f"\n📋 Прочитано из буфера ({len(clip_text)} симв.):\n{clip_text[:200]}...")
            record_undo(data)
            if HAS_NLP:
                nlp.process_natural_language(clip_text, data, stats); save_stats(stats); save_data(data)
            else:
                ts = datetime.now().strftime("%H.%M_%d.%m.%y")
                current_content[f"Буфер_{ts}"] = {"__type__": "note", "text": clip_text, "created_at": time.time(), "command_history": [f'\\написать "Буфер_{ts}" "{clip_text}"']}
                save_data(data); print("📝 Сохранено как заметка в текущей папке.")

        elif user_input_lower.startswith("\\экспорт") or user_input_lower.startswith("\\export"):
            args = user_input.split()
            export_to_downloads(args[1] if len(args) > 1 else None)

        elif user_input_lower in ["\\импорт", "\\import"]:
            imported = import_from_explorer()
            if imported:
                record_undo(data); data = imported; save_data(data); path_history = [(t("main_menu"), data)]; print(t("import_ok"))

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
                    for name, task_data, path in sorted(ip_tasks, key=lambda x: x[1]["importance"], reverse=True):
                        print(f"  🔥 {name} [{t('importance_label')}: {task_data['importance']}] ({t('search_found_in')}: {path})")
                if other_tasks:
                    print(f" ── {t('tasks_title')}")
                    for name, task_data, path in sorted(other_tasks, key=lambda x: x[1]["importance"], reverse=True):
                        print(f"  ✅ {name} [{t('importance_label')}: {task_data['importance']}] ({t('search_found_in')}: {path})")
            print("="*50)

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
            render_tree(tree_target, prefix=" "); print("="*50)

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
                        print(f" ✅ {t_name} [{t('importance_label')}: {t_data['importance']}] [{t('status_label')}: {t(status_key)}] ({t('search_found_in')}: {t_path})")
                    elif res_type == "folder": print(f" 📂 {t_name} ({t('search_found_in')}: {t_path})")
                    elif res_type == "note": print(f" 📝 [Заметка] {t_name} ({t('search_found_in')}: {t_path})")
            print("="*50)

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

        elif user_input.startswith("\\файл ") or user_input.startswith("\\file "):
            prefix_len = len("\\файл ") if user_input.startswith("\\файл ") else len("\\file ")
            t_name = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip()
            if t_name in current_content and current_content[t_name]["__type__"] == "task":
                root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True)
                f_path = filedialog.askopenfilename(title="Выберите локальный файл для прикрепления"); root.destroy()
                if f_path:
                    record_undo(data); current_content[t_name]["attached_file"] = f_path
                    log_object_command(current_content[t_name], f'\\файл "{t_name}" "{f_path}"'); save_data(data); print(t("file_linked"))
            else: print(t("err_not_found"))

        elif user_input.startswith("\\открыть файл ") or user_input.startswith("\\open file "):
            prefix_len = len("\\открыть файл ") if user_input.startswith("\\открыть файл ") else len("\\open file ")
            t_name = " ".join(parse_args_smart(user_input[prefix_len:].strip())).strip()
            if t_name in current_content and current_content[t_name].get("attached_file"):
                f_path = current_content[t_name]["attached_file"]
                if os.path.exists(f_path):
                    if HAS_NLP: nlp.launch_workspace_context(current_content[t_name])
                    else: os.startfile(f_path)
                else: print("❌ Файл был перемещён или удалён с диска.")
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
                print(f"✂️ Задача разбита на {cnt} связанных этапов!")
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
                save_stats(stats); save_data(data); print(f"🗑️ Удалено задач: {len(matched_keys)}")
            elif " в " in raw_text or " to " in raw_text:
                sep = " в " if " в " in raw_text else " to "
                target_f = find_folder_node(data, " ".join(parse_args_smart(raw_text.split(sep)[-1])).strip())
                if target_f:
                    for k in matched_keys: target_f["__content__"][k] = current_content.pop(k); stats["moves_count"] += 1
                    save_stats(stats); save_data(data); print(f"📦 Перенесено задач: {len(matched_keys)}")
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
                    if current_content[t_name].get("deadline"):
                        stats.setdefault("deadline_postpones", {})[t_name] = stats.get("deadline_postpones", {}).get(t_name, 0) + 1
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
                if deploy_project_template(current_content, parts[0].lower(), u_name):
                    stats["files_created"] += 4; save_stats(stats); save_data(data); print(t("template_ok"))
                else: print(t("err_not_found")); UNDO_STACK.pop()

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

        elif user_input.startswith("\\создать шаблон ") or user_input.startswith("\\create template "):
            prefix_len = len("\\создать шаблон ") if user_input.startswith("\\создать шаблон ") else len("\\create template ")
            parts = parse_args_smart(user_input[prefix_len:].strip())
            if len(parts) < 2:
                print("❌ Формат: \\создать шаблон \"имя папки\" \"имя шаблона\""); continue
            src_folder_name = parts[0].strip()
            new_tpl_name = " ".join(parts[1:]).strip().lower()
            src_node = current_content.get(src_folder_name) if (src_folder_name in current_content and current_content[src_folder_name].get("__type__") == "folder") else find_folder_node(data, src_folder_name)
            if not src_node:
                print(t("err_not_found")); continue
            custom_tpls = load_json_file(TEMPLATES_FILE, {})
            custom_tpls[new_tpl_name] = copy.deepcopy(src_node)
            save_json_file(TEMPLATES_FILE, custom_tpls)
            print(f"🏗️ Папка '{src_folder_name}' успешно сохранена как шаблон '{new_tpl_name}'! (Развернуть: \\шаблон \"{new_tpl_name}\" \"новое имя\")")

        elif user_input.startswith("\\удалить ") or user_input.startswith("\\delete "):
            prefix_len = len("\\удалить ") if user_input.startswith("\\удалить ") else len("\\delete ")
            targets = parse_comma_list(user_input[prefix_len:].strip())
            if not targets: print(t("err_empty_name")); continue
            record_undo(data); deleted_count = 0
            for obj_n in targets:
                if obj_n in current_content:
                    if current_content[obj_n].get("__type__") == "task" and current_content[obj_n].get("status") == "в процессе":
                        print(f"❌ [{obj_n}]: {t('err_in_progress_delete')}")
                    else: del current_content[obj_n]; stats["files_deleted"] += 1; deleted_count += 1
                else: print(f"❌ [{obj_n}]: {t('err_not_found')}")
            if deleted_count > 0: save_stats(stats); save_data(data); print(f"🗑️ Удалено объектов: {deleted_count}")
            else: UNDO_STACK.pop()

        elif user_input in current_content:
            obj_type = current_content[user_input]["__type__"]
            if obj_type == "folder": path_history.append((user_input, current_content[user_input])); print("➡️ ...")
            elif obj_type == "note": read_note_interactive(user_input, current_content[user_input], current_content)
        else: print(t("err_unknown"))

if __name__ == "__main__":
    main()