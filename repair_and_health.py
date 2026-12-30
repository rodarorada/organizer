import json
import os
import time
import shutil
import copy
import shlex
import re
from datetime import datetime

# Автоматически находим ту же системную папку, где хранятся данные основного органайзера
APP_DIR = "C:\\MyOrganizer_Data" if os.name == "nt" else os.path.join(os.path.expanduser("~"), ".my_organizer")
DB_FILE = os.path.join(APP_DIR, "organizer_data.json")
STATS_FILE = os.path.join(APP_DIR, "organizer_stats.json")
ARCHIVE_FILE = os.path.join(APP_DIR, "organizer_archive.json")
BACKUP_DIR = os.path.join(APP_DIR, "organizer_backups")

def create_safety_snapshot():
    if not os.path.exists(DB_FILE):
        return None
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    snap_path = os.path.join(BACKUP_DIR, f"pre_repair_{ts}.json")
    shutil.copy2(DB_FILE, snap_path)
    return snap_path

LOG_FILE = os.path.join(APP_DIR, "doctor.log")

def write_doctor_log(action_text):
    """Записывает каждое действие доктора с точным временем в текстовый журнал."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {action_text}\n")
    except Exception:
        pass

def load_database():
    if not os.path.exists(DB_FILE):
        print(f"❌ Файл базы данных не найден по пути: {DB_FILE}")
        return None
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"🛑 КРИТИЧЕСКАЯ ОШИБКА JSON: Файл повреждён на строке {e.lineno}, столбец {e.colno}.")
        return None

def save_database(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def parse_args_smart(text):
    try:
        return shlex.split(text)
    except ValueError:
        return text.replace('"', '').replace("'", '').split()

def collect_all_entities(node, current_path=""):
    """Собирает плоский список всех папок, задач и заметок с их путями и ссылками на объекты."""
    entities = []
    content = node.get("__content__", {})
    for name, item in content.items():
        itype = item.get("__type__", "unknown")
        full_path = f"{current_path} ➔ {name}" if current_path else name
        entities.append((itype, name, item, full_path, node))
        if itype == "folder":
            entities.extend(collect_all_entities(item, full_path))
    return entities

def find_target_subtree(node, target_name):
    """Ищет конкретную папку или задачу по имени в любом месте дерева."""
    content = node.get("__content__", {})
    if target_name in content:
        return content[target_name], target_name
    for name, item in content.items():
        if item.get("__type__") == "folder":
            found_node, found_name = find_target_subtree(item, target_name)
            if found_node:
                return found_node, found_name
    return None, None

def extract_date_and_boost(tokens):
    """Универсальный парсер: ищет дату (с временем или без) и буст среди списка аргументов."""
    deadline_str = None
    boost_rate = 0
    used_indices = set()

    for i, tok in enumerate(tokens):
        # Вариант А: найдена пара [ЧЧ.ММ] [ДД.ММ.ГГ(ГГ)]
        if i + 1 < len(tokens) and "." in tok and "." in tokens[i + 1]:
            if len(tok.split(".")) == 2 and len(tokens[i + 1].split(".")) == 3:
                yp = tokens[i + 1].split(".")[-1]
                mask = "%H.%M %d.%m.%y" if len(yp) == 2 else "%H.%M %d.%m.%Y"
                try:
                    dt_obj = datetime.strptime(f"{tok} {tokens[i + 1]}", mask)
                    deadline_str = dt_obj.strftime("%H.%M %d.%m.%Y")
                    used_indices.update([i, i + 1])
                    if i + 2 < len(tokens) and tokens[i + 2].isdigit():
                        boost_rate = int(tokens[i + 2])
                        used_indices.add(i + 2)
                    else:
                        boost_rate = 2
                    break
                except ValueError:
                    pass

        # Вариант Б: найдена ТОЛЬКО дата [ДД.ММ.ГГ(ГГ)] без времени -> ставим 23.59
        if "." in tok and len(tok.split(".")) == 3:
            yp = tok.split(".")[-1]
            mask = "%d.%m.%y" if len(yp) == 2 else "%d.%m.%Y"
            try:
                dt_obj = datetime.strptime(tok, mask).replace(hour=23, minute=59)
                deadline_str = dt_obj.strftime("%H.%M %d.%m.%Y")
                used_indices.add(i)
                if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                    boost_rate = int(tokens[i + 1])
                    used_indices.add(i + 1)
                else:
                    boost_rate = 2
                break
            except ValueError:
                pass

    clean_desc_tokens = [t for idx, t in enumerate(tokens) if idx not in used_indices]
    return deadline_str, boost_rate, " ".join(clean_desc_tokens).strip()

def rebuild_object_from_history(obj_name, obj_item):
    """Воспроизводит полную хронологию команд (command_history) для любой задачи или заметки."""
    history = obj_item.get("command_history", [])
    if not history and obj_item.get("raw_command"):
        history = [obj_item["raw_command"]]

    itype = obj_item.get("__type__")

    if not history:
        if itype == "task" and obj_item.get("description") and not obj_item.get("deadline"):
            dl_str, boost, clean_desc = extract_date_and_boost(parse_args_smart(obj_item["description"]))
            if dl_str:
                obj_item["deadline"] = dl_str
                obj_item["importance_boost_rate"] = boost
                obj_item["description"] = clean_desc
                return True, f"Вылечено: дата {dl_str} извлечена из описания"
        return False, "Нет истории команд"

    applied = 0
    for cmd in history:
        low = cmd.lower().strip()

        # --- ВЕТКА ЗАДАЧ ---
        if itype == "task":
            if low.startswith(("\\создать задачу ", "\\создать задача ", "\\create task ")):
                pref_len = next(len(p) for p in ["\\создать задачу ", "\\создать задача ", "\\create task "] if low.startswith(p))
                params = parse_args_smart(cmd[pref_len:].strip())
                imp_idx = next((idx for idx, p in enumerate(params) if p.isdigit()), -1)
                if imp_idx > 0:
                    obj_item["base_importance"] = int(params[imp_idx])
                    obj_item["importance"] = int(params[imp_idx])
                    dl_str, boost, desc = extract_date_and_boost(params[imp_idx + 1:])
                    obj_item["deadline"] = dl_str; obj_item["importance_boost_rate"] = boost; obj_item["description"] = desc
                    applied += 1
            elif low.startswith(("\\дедлайн ", "\\deadline ")):
                pref_len = len("\\дедлайн ") if low.startswith("\\дедлайн ") else len("\\deadline ")
                params = parse_args_smart(cmd[pref_len:].strip())
                date_idx = next((i for i, tok in enumerate(params) if "." in tok and len(tok.split(".")) in [2, 3]), -1)
                if date_idx > 0:
                    dl_str, boost_val, _ = extract_date_and_boost(params[date_idx:])
                    if dl_str:
                        obj_item["deadline"] = dl_str; obj_item["importance_boost_rate"] = boost_val; applied += 1
            elif low.startswith(("\\изменить важность ", "\\change importance ")):
                params = parse_args_smart(cmd.split(maxsplit=2)[-1])
                if params and params[-1].isdigit():
                    obj_item["base_importance"] = int(params[-1]); obj_item["importance"] = int(params[-1]); applied += 1
            elif low.startswith(("\\изменить описание ", "\\change description ")):
                pref_len = len("\\изменить описание ") if low.startswith("\\изменить описание ") else len("\\change description ")
                params = parse_args_smart(cmd[pref_len:].strip())
                if len(params) >= 2: obj_item["description"] = " ".join(params[1:]).strip(); applied += 1
            elif low.startswith(("\\оценка ", "\\estimate ")):
                params = parse_args_smart(cmd.split(maxsplit=1)[1])
                if params and params[-1].isdigit(): obj_item["est_minutes"] = int(params[-1]); applied += 1
            elif low.startswith(("\\повтор ", "\\repeat ")):
                params = parse_args_smart(cmd.split(maxsplit=1)[1])
                if params and params[-1].isdigit(): obj_item["repeat_days"] = int(params[-1]); applied += 1
            elif low.startswith(("\\требует ", "\\requires ")):
                sep = " от " if " от " in cmd else " from "
                if sep in cmd:
                    obj_item["depends_on"] = " ".join(parse_args_smart(cmd.split(sep, 1)[1])).strip(); applied += 1
            elif low.startswith(("\\связать ", "\\link ")):
                sep = " с " if " с " in cmd else " with "
                if sep in cmd:
                    obj_item["linked_note"] = " ".join(parse_args_smart(cmd.split(sep, 1)[1])).strip(); applied += 1

        # --- ВЕТКА ЗАМЕТОК ---
        elif itype == "note":
            if low.startswith(("\\написать ", "\\write ")):
                pref_len = len("\\написать ") if low.startswith("\\написать ") else len("\\write ")
                parts = parse_args_smart(cmd[pref_len:].strip())
                obj_item["text"] = " ".join(parts[1:]).strip() if len(parts) > 1 else ""
                applied += 1
            elif low.startswith(("\\инбокс ", "\\inbox ")):
                pref_len = len("\\инбокс ") if low.startswith("\\инбокс ") else len("\\inbox ")
                obj_item["text"] = cmd[pref_len:].strip(); applied += 1
            elif low.startswith(("\\дописать ", "\\append ")):
                pref_len = len("\\дописать ") if low.startswith("\\дописать ") else len("\\append ")
                parts = parse_args_smart(cmd[pref_len:].strip())
                if len(parts) >= 2:
                    add_t = " ".join(parts[1:]).strip()
                    old_t = obj_item.get("text", "")
                    obj_item["text"] = (old_t + "\n" + add_t) if old_t else add_t
                    applied += 1
            elif low.startswith(("\\чек ", "\\check ")):
                parts = parse_args_smart(cmd.split(maxsplit=1)[1])
                if len(parts) >= 2 and parts[-1].isdigit():
                    idx = int(parts[-1]) - 1
                    lines = obj_item.get("text", "").split("\n")
                    if 0 <= idx < len(lines):
                        if "- [ ]" in lines[idx]: lines[idx] = lines[idx].replace("- [ ]", "- [x]")
                        elif "- [x]" in lines[idx]: lines[idx] = lines[idx].replace("- [x]", "- [ ]")
                        obj_item["text"] = "\n".join(lines); applied += 1
            elif low.startswith("edit_line:"):
                # Внутренние команды построчного редактора \править
                _, sub_cmd = cmd.split(":", 1)
                ep = sub_cmd.strip().split(maxsplit=2)
                lines = obj_item.get("text", "").split("\n")
                if len(ep) >= 2 and ep[1].isdigit():
                    idx = int(ep[1]) - 1
                    if ep[0] == "d" and 0 <= idx < len(lines): lines.pop(idx); applied += 1
                    elif ep[0] == "e" and len(ep) == 3 and 0 <= idx < len(lines): lines[idx] = ep[2]; applied += 1
                    elif ep[0] == "i" and len(ep) == 3 and 0 <= idx <= len(lines): lines.insert(idx, ep[2]); applied += 1
                    obj_item["text"] = "\n".join(lines)

    if applied > 0:
        obj_item["command_history"] = history
        return True, f"Воспроизведено изменений из истории: {applied}"
    return False, "Не удалось применить историю"

def normalize_date_format(date_str):
    """Переводит старые даты формата ДД.ММ.26 в эталонный ДД.ММ.2026."""
    if not date_str:
        return None, False
    try:
        parts = date_str.split()
        if len(parts) != 2:
            return date_str, False
        year_part = parts[1].split(".")[-1]
        if len(year_part) == 2:
            dt_obj = datetime.strptime(date_str, "%H.%M %d.%m.%y")
            return dt_obj.strftime("%H.%M %d.%m.%Y"), True
        datetime.strptime(date_str, "%H.%M %d.%m.%Y")
        return date_str, False
    except ValueError:
        return "BROKEN", True
    
def run_full_health_check(data, auto_fix=False):
    print("\n" + "🩺" + "="*20 + " ДИАГНОСТИКА ЦЕЛОСТНОСТИ БАЗЫ " + "="*20)
    entities = collect_all_entities(data)
    
    all_note_names = {name.lower() for itype, name, _, _, _ in entities if itype == "note"}
    all_active_tasks = {name.lower() for itype, name, _, _, _ in entities if itype == "task"}
    
    issues_found = 0
    fixed_count = 0

    for itype, name, item, path, parent_node in entities:
        # 1. Проверка структуры узла
        if "__type__" not in item:
            issues_found += 1
            print(f"  ⚠️ [Структура] Объект '{path}' не имеет поля __type__.")
            if auto_fix:
                item["__type__"] = "folder" if "__content__" in item else "note"
                fixed_count += 1

        # 2. Глубокая проверка задач
        if itype == "task":
            # Проверка приоритетов
            if "base_importance" not in item or not isinstance(item["base_importance"], int):
                issues_found += 1
                print(f"  ⚠️ [Приоритет] У задачи '{path}' повреждён base_importance.")
                if auto_fix:
                    val = item.get("importance", 5)
                    item["base_importance"] = val if isinstance(val, int) else 5
                    item["importance"] = item["base_importance"]
                    fixed_count += 1

            # Проверка формата дедлайна (2-значный год или битая строка)
            dl = item.get("deadline")
            if dl:
                norm_dl, was_changed = normalize_date_format(dl)
                if norm_dl == "BROKEN":
                    issues_found += 1
                    print(f"  ❌ [Дедлайн] У задачи '{path}' нечитаемая дата: '{dl}'.")
                    if auto_fix:
                        item["deadline"] = None
                        fixed_count += 1
                elif was_changed:
                    issues_found += 1
                    print(f"  ⚠️ [Формат даты] У задачи '{path}' устаревший год ('{dl}' ➔ '{norm_dl}').")
                    if auto_fix:
                        item["deadline"] = norm_dl
                        fixed_count += 1

            # Проверка битых ссылок на заметки (\связать)
            linked = item.get("linked_note")
            if linked and linked.lower() not in all_note_names:
                issues_found += 1
                print(f"  🔗 [Битая ссылка] Задача '{path}' ссылается на несуществующую заметку '{linked}'.")
                if auto_fix:
                    del item["linked_note"]
                    fixed_count += 1

            # Проверка зависших зависимостей (\требует)
            dep = item.get("depends_on")
            if dep and dep.lower() not in all_active_tasks:
                issues_found += 1
                print(f"  🔒 [Зависимость] Задача '{path}' ждёт '{dep}', которой уже нет в активных.")
                if auto_fix:
                    del item["depends_on"]
                    fixed_count += 1

            # Проверка некорректного статуса
            if item.get("status") not in ["создано", "в процессе"]:
                issues_found += 1
                print(f"  ⚠️ [Статус] У задачи '{path}' неизвестный статус '{item.get('status')}'.")
                if auto_fix:
                    item["status"] = "создано"
                    fixed_count += 1

    print("-" * 68)
    print(f"📊 Итого просканировано объектов: {len(entities)}")
    print(f"🔍 Найдено проблем и несоответствий: {issues_found}")
    if auto_fix:
        print(f"🛠️ Автоматически вылечено проблем: {fixed_count}")
    print("="*68)
    return fixed_count > 0

def rebuild_all_from_history(data):
    print("\n" + "🔄" + "="*18 + " ПЕРЕСБОРКА ИЗ ИСХОДНЫХ КОМАНД " + "="*18)
    entities = collect_all_entities(data)
    rebuilt_count = 0
    skipped_count = 0

    for itype, name, item, path, _ in entities:
        if itype == "task" or itype == "note":
            success, msg = rebuild_object_from_history(name, item)
            if success:
                print(f"  ✅ [{path}] ➔ {msg}")
                rebuilt_count += 1
            else:
                print(f"  ⏭️ [{path}] ➔ Пропущено ({msg})")
                skipped_count += 1

    print("-" * 68)
    print(f"📊 Итого пересобрано задач: {rebuilt_count} | Пропущено (старые без истории): {skipped_count}")
    print("="*68)
    return rebuilt_count > 0

def targeted_repair(data, target_name, mode):
    """Точечный ремонт выбранной папки (рекурсивно со всеми подпапками) или конкретной задачи."""
    target_node, found_name = find_target_subtree(data, target_name)
    if not target_node:
        print(f"❌ Объект или папка '{target_name}' не найдены в базе данных.")
        return False

    tasks_to_heal = []
    if target_node.get("__type__") == "task":
        tasks_to_heal.append((found_name, target_node, found_name))
    elif target_node.get("__type__") == "folder":
        sub_entities = collect_all_entities(target_node, found_name)
        for itype, name, item, path, _ in sub_entities:
            if itype == "task" or itype == "note":
                tasks_to_heal.append((name, item, path))
    else:
        print(f"⚠️ Объект '{found_name}' является заметкой, а не задачей или папкой.")
        return False

    if not tasks_to_heal:
        print(f"ℹ️ Внутри '{found_name}' нет ни одной задачи для лечения.")
        return False

    print(f"\n🎯 Найдено задач в целевой ветке '{found_name}': {len(tasks_to_heal)}")
    healed = 0

    for t_name, t_obj, t_path in tasks_to_heal:
        if mode == "1":
            # Режим 1: Пересобрать из исходной команды raw_command
            ok, msg = rebuild_object_from_history(t_name, t_obj)
            if ok:
                print(f"  ✅ [{t_path}] ➔ Пересобрано из исходной команды")
                healed += 1
            else:
                print(f"  ⚠️ [{t_path}] ➔ {msg}")
        elif mode == "2":
            # Режим 2: Сбросить набежавшие штрафы/бусты до базовой важности и обновить дату создания
            t_obj["importance"] = t_obj.get("base_importance", 5)
            t_obj["created_at"] = time.time()
            print(f"  ♻️ [{t_path}] ➔ Приоритет сброшен до {t_obj['importance']}, таймер буста обнулён")
            healed += 1
        elif mode == "3":
            # Режим 3: Починить устаревший формат даты (26 -> 2026) без изменения текста
            dl = t_obj.get("deadline")
            if dl:
                norm_dl, changed = normalize_date_format(dl)
                if norm_dl == "BROKEN":
                    t_obj["deadline"] = None
                    print(f"  🗑️ [{t_path}] ➔ Битый дедлайн очищен")
                    healed += 1
                elif changed:
                    t_obj["deadline"] = norm_dl
                    print(f"  📅 [{t_path}] ➔ Дата обновлена: {dl} ➔ {norm_dl}")
                    healed += 1
                else:
                    print(f"  👌 [{t_path}] ➔ Дата в норме ({dl})")
            else:
                print(f"  ⏭️ [{t_path}] ➔ Дедлайн не задан")
        elif mode == "4":
            # Режим 4: Полностью снять дедлайн и бусты с задач в этой ветке
            t_obj["deadline"] = None
            t_obj["importance_boost_rate"] = 0
            t_obj["importance"] = t_obj.get("base_importance", 5)
            print(f"  🧹 [{t_path}] ➔ Дедлайн и буст полностью удалены")
            healed += 1

    print(f"\n✨ Точечное лечение завершено. Обработано задач: {healed}")
    return healed > 0

def verify_auxiliary_files():
    print("\n" + "📂" + "="*18 + " ПРОВЕРКА ВСПОМОГАТЕЛЬНЫХ ФАЙЛОВ " + "="*18)
    
    # 1. Проверка файла статистики
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                st = json.load(f)
            print(f"  ✅ Статистика (organizer_stats.json): OK (Задач создано: {st.get('tasks_created', 0)})")
        except Exception as e:
            print(f"  ❌ Статистика повреждена ({e}). Будет пересоздана при запуске органайзера.")
    else:
        print("  ℹ️ Файл статистики ещё не создан.")

    # 2. Проверка архива
    if os.path.exists(ARCHIVE_FILE):
        try:
            with open(ARCHIVE_FILE, "r", encoding="utf-8") as f:
                arch = json.load(f)
            if isinstance(arch, list):
                print(f"  ✅ Архив закрытых дел (organizer_archive.json): OK (Записей: {len(arch)})")
            else:
                print("  ⚠️ Архив имеет неверный формат (не список).")
        except Exception as e:
            print(f"  ❌ Архив повреждён ({e}).")
    else:
        print("  ℹ️ Файл архива ещё не создан.")

    # 3. Проверка слотов бэкапов
    if os.path.exists(BACKUP_DIR):
        b_files = [f for f in os.listdir(BACKUP_DIR) if f.endswith(".json")]
        valid_b = 0
        for bf in b_files:
            try:
                with open(os.path.join(BACKUP_DIR, bf), "r", encoding="utf-8") as f:
                    json.load(f)
                valid_b += 1
            except Exception:
                print(f"  ❌ Повреждённый бэкап: {bf}")
        print(f"  ✅ Бэкапы в хранилище: {valid_b} из {len(b_files)} файлов исправны.")
    print("="*68)

def main_doctor():
    print("\n" + "🏥" + "="*20 + " СИСТЕМА ДИАГНОСТИКИ И ЛЕЧЕНИЯ БАЗЫ " + "="*20)
    print(f"Целевая директория: {APP_DIR}")
    
    while True:
        print("\nВыберите режим работы:")
        print("  [1] 🩺 Только диагностика (проверить всю базу без изменений)")
        print("  [2] 🛠️ Полное авто-лечение всей базы (исправить даты, битые ссылки, статусы)")
        print("  [3] 🔄 Пересобрать ВСЕ задачи из их исходных команд (raw_command)")
        print("  [4] 🎯 Точечный ремонт (выбрать конкретную папку/подпапки или одну задачу)")
        print("  [5] 📂 Проверить здоровье статистики, архива и файлов бэкапов")
        print("  [0] 🚪 Выход")
        
        choice = input("\nВведите номер действия: ").strip()
        
        if choice == "0":
            print("👋 Завершение работы утилиты диагностики.")
            break
            
        elif choice == "5":
            verify_auxiliary_files()
            continue

        data = load_database()
        if data is None:
            continue

        if choice == "1":
            run_full_health_check(data, auto_fix=False)
            
        elif choice == "2":
            snap = create_safety_snapshot()
            print(f"💾 Создан страховочный снимок перед лечением: {snap}")
            if run_full_health_check(data, auto_fix=True):
                save_database(data)
                print("✅ Исправления успешно записаны в основную базу данных!")
            else:
                print("✨ База полностью здорова, перезапись не потребовалась.")
                
        elif choice == "3":
            snap = create_safety_snapshot()
            print(f"💾 Создан страховочный снимок перед пересборкой: {snap}")
            if rebuild_all_from_history(data):
                save_database(data)
                print("✅ Пересобранные задачи сохранены в базу!")
                
        elif choice == "4":
            target = input("Введите точное название папки или задачи (без кавычек): ").strip()
            if not target:
                continue
            print("\nЧто сделать с найденными задачами в этой ветке?")
            print("  [1] Пересобрать заново из исходных команд создания (raw_command)")
            print("  [2] Сбросить штрафы/бусты до базовой важности и обнулить таймер")
            print("  [3] Починить устаревший формат года в дедлайнах (26 -> 2026)")
            print("  [4] Полностью удалить дедлайны и бусты у задач в этой ветке")
            sub_mode = input("Выберите режим (1-4): ").strip()
            
            if sub_mode in ["1", "2", "3", "4"]:
                snap = create_safety_snapshot()
                print(f"💾 Создан страховочный снимок: {snap}")
                if targeted_repair(data, target, sub_mode):
                    save_database(data)
                    print("✅ Точечные изменения успешно сохранены!")
            else:
                print("❌ Неверный выбор режима.")
        else:
            print("❌ Неизвестная команда. Введите число от 0 до 5.")

if __name__ == "__main__":
    main_doctor()