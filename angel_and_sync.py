import os
import json
import time
import socket
import threading
import subprocess
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

APP_DIR = "C:\\MyOrganizer_Data" if os.name == "nt" else os.path.join(os.path.expanduser("~"), ".my_organizer")
DB_FILE = os.path.join(APP_DIR, "organizer_data.json")
STATS_FILE = os.path.join(APP_DIR, "organizer_stats.json")
SANDBOX_FILE = os.path.join(APP_DIR, "mobile_sandbox.json")

# Чёрный список процессов, за которые Ангел-хранитель будет ругаться во время работы
DISTRACTION_PROCESSES = {
    "steam.exe", "epicgameslauncher.exe", "battlenet.exe", "riotclientservices.exe",
    "dota2.exe", "cs2.exe", "valorant.exe", "minecraft.exe", "robloxplayerbeta.exe",
    "genshinimpact.exe", "discord.exe"
}

SYNC_PORT = 8765

import secrets
import ctypes

# Флаги Windows API для предотвращения сна (как в YouTube)
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

WAIT_STATE = {
    "active": False,
    "max_misses": 0,
    "current_misses": 0,
    "last_contact": 0.0
}

def wait_mode_watchdog_loop():
    """Следит за режимом 'ожидание N': каждые 5 минут проверяет активность устройств."""
    CHECK_INTERVAL = 300  # 5 минут (300 секунд)
    while True:
        time.sleep(5)
        if not WAIT_STATE["active"]:
            continue

        elapsed = time.time() - WAIT_STATE["last_contact"]
        if elapsed >= CHECK_INTERVAL:
            WAIT_STATE["current_misses"] += 1
            WAIT_STATE["last_contact"] = time.time()
            misses = WAIT_STATE["current_misses"]
            max_m = WAIT_STATE["max_misses"]

            write_angel_log(f"⏳ [ОЖИДАНИЕ] Ни одно устройство не вышло на связь за 5 мин. Пропуск {misses}/{max_m}.")

            if misses >= max_m:
                WAIT_STATE["active"] = False
                set_windows_keep_awake(False)
                write_angel_log(f"🛑 [ОЖИДАНИЕ ЗАВЕРШЕНО] Достигнут лимит пропусков ({max_m}/{max_m}). Блокировка сна Windows снята, выход из режима ожидания.")

def set_windows_keep_awake(enable: bool):
    """Блокирует или разрешает переход Windows в спящий режим и выключение экрана."""
    if os.name != "nt":
        return
    try:
        if enable:
            ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            )
        else:
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
    except Exception as e:
        write_angel_log(f"⚠️ Не удалось изменить режим энергосбережения Windows: {e}")

def register_device_activity(dev_name="Устройство"):
    """Сбрасывает таймер 5 минут и счётчик пропусков при любом контакте с телефоном."""
    if WAIT_STATE["active"]:
        WAIT_STATE["last_contact"] = time.time()
        if WAIT_STATE["current_misses"] > 0:
            write_angel_log(f"📶 Связь с '{dev_name}' восстановлена! Счётчик пропусков сброшен (0/{WAIT_STATE['max_misses']}).")
        WAIT_STATE["current_misses"] = 0

ANGEL_LOG_FILE = os.path.join(APP_DIR, "angel.log")
SECURITY_FILE = os.path.join(APP_DIR, "angel_security.json")

def write_angel_log(msg):
    """Пишет события безопасности и надзора в журнал angel.log."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with open(ANGEL_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def load_security():
    default_sec = {"max_devices": 1, "active_pin": None, "devices": {}}
    if os.path.exists(SECURITY_FILE):
        try:
            with open(SECURITY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k, v in default_sec.items():
                    if k not in data: data[k] = v
                return data
        except Exception:
            pass
    return default_sec

def save_security(sec_data):
    with open(SECURITY_FILE, "w", encoding="utf-8") as f:
        json.dump(sec_data, f, ensure_ascii=False, indent=4)

def verify_and_rotate_token(headers, client_ip):
    """Проверяет ID устройства и Rolling Token. При успехе выдаёт новый токен на следующий раз."""
    dev_id = headers.get("X-Device-ID", "")
    token = headers.get("X-Rolling-Token", "")
    sec = load_security()
    devices = sec.get("devices", {})

    if dev_id not in devices:
        write_angel_log(f"🚨 БЛОКИРОВКА: Неизвестное устройство ({client_ip}) попыталось подключиться! ID: '{dev_id}'")
        return False, None

    dev_info = devices[dev_id]
    # Проверяем текущий токен (или предыдущий на случай сбоя сети при прошлом ответе)
    if token not in [dev_info.get("token"), dev_info.get("prev_token")] or not token:
        write_angel_log(f"🚨 БЛОКИРОВКА: Неверный динамический токен от '{dev_info['name']}' ({client_ip})!")
        return False, None

    # Генерируем новый одноразовый ключ для следующего запроса
    new_token = secrets.token_hex(16)
    dev_info["prev_token"] = dev_info.get("token")
    dev_info["token"] = new_token
    dev_info["last_seen"] = datetime.now().strftime("%H:%M:%S %d.%m.%Y")
    save_security(sec)
    register_device_activity(dev_info.get("name", dev_id))
    return True, new_token
    return True, new_token

def send_windows_notification(title, message):
    """Отправляет всплывающее уведомление Windows без сворачивания активного окна консоли."""
    if os.name != "nt":
        print(f"\n🔔 [{title}]: {message}")
        return
    ps_script = f"""
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
    $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
    $toastXml = [xml] $template.GetXml()
    $toastXml.GetElementsByTagName("text")[0].AppendChild($toastXml.CreateTextNode("{title}")) > $null
    $toastXml.GetElementsByTagName("text")[1].AppendChild($toastXml.CreateTextNode("{message}")) > $null
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($toastXml.OuterXml)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("MyOrganizer Angel").Show($toast)
    """
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000  # CREATE_NO_WINDOW: не перехватывает фокус и не сворачивает консоль
        )
    except Exception:
        print(f"\n🔔 [{title}]: {message}")

def has_active_task_in_progress():
    """Проверяет, есть ли сейчас в базе хотя бы одна задача в статусе 'в процессе'."""
    if not os.path.exists(DB_FILE):
        return False, ""
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return False, ""

    def scan(node):
        content = node.get("__content__", {})
        for name, item in content.items():
            if item.get("__type__") == "task" and item.get("status") == "в процессе":
                return True, name
            elif item.get("__type__") == "folder":
                found, t_name = scan(item)
                if found:
                    return True, t_name
        return False, ""

    return scan(data)

def get_running_distractions():
    """Сканирует диспетчер задач Windows на наличие запущенных игр/лаунчеров."""
    if os.name != "nt":
        return []
    try:
        output = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"], text=True, stderr=subprocess.DEVNULL)
        found = set()
        for line in output.splitlines():
            parts = line.split(",")
            if parts:
                proc_name = parts[0].strip('"').lower()
                if proc_name in DISTRACTION_PROCESSES:
                    found.add(proc_name)
        return list(found)
    except Exception:
        return []
    
def guardian_angel_loop():
    """Фоновый цикл надзора: каждые 4 секунды проверяет фокус и начисляет секунды отвлечения."""
    last_notify_time = 0
    while True:
        time.sleep(4)
        is_working, task_name = has_active_task_in_progress()
        if not is_working:
            continue

        distractions = get_running_distractions()
        if distractions:
            # Накручиваем время отвлечения в общую статистику
            if os.path.exists(STATS_FILE):
                try:
                    with open(STATS_FILE, "r", encoding="utf-8") as f:
                        st = json.load(f)
                    st["distraction_seconds"] = st.get("distraction_seconds", 0) + 4
                    with open(STATS_FILE, "w", encoding="utf-8") as f:
                        json.dump(st, f, ensure_ascii=False, indent=4)
                except Exception:
                    pass

            # Отправляем уведомление Windows не чаще раза в 45 секунд, чтобы не спамить
            now = time.time()
            if now - last_notify_time >= 45:
                apps_str = ", ".join(distractions)
                send_windows_notification(
                    "Ангел-Хранитель Органайзера 😠",
                    f"Запущено ({apps_str}), пока висит задача: «{task_name}»! Вернись к работе!"
                )
                print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ Замечено отвлечение ({apps_str}) при задаче '{task_name}'!")
                last_notify_time = now

class MobileSyncHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        client_ip = self.client_address[0]
        sec = load_security()
        # Временное окно: если ни одно устройство ещё не привязано, пускаем скачать обновление кода
        # Разрешаем скачать обновление кода, пока активен одноразовый PIN для привязки нового устройства
        is_bootstrap_update = (sec.get("active_pin") is not None and self.path.startswith("/code/"))
        
        ok, next_token = verify_and_rotate_token(self.headers, client_ip)
        if not ok and not is_bootstrap_update:
            return  # Тихо игнорируем неавторизованный запрос

        if self.path == "/ping":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            if next_token:
                self.send_header("X-Next-Token", next_token)
            self.end_headers()
            self.wfile.write(b"PONG")
            return

        if self.path == "/pull":
            if os.path.exists(DB_FILE):
                with open(DB_FILE, "rb") as f: payload = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                if next_token: self.send_header("X-Next-Token", next_token)
                self.end_headers()
                self.wfile.write(payload)
                write_angel_log(f"📤 База отправлена на устройство ({client_ip}). Ключ обновлён.")
            else:
                self.send_response(404); self.end_headers()

        elif self.path.startswith("/code/"):
            filename = self.path.replace("/code/", "", 1)
            allowed = {"mobile_organizer.py", "repair_and_health.py", "context_engine.py"}
            target_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
            if filename in allowed and os.path.exists(target_path):
                with open(target_path, "rb") as f: code_bytes = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                if next_token: self.send_header("X-Next-Token", next_token)
                self.end_headers()
                self.wfile.write(code_bytes)
                write_angel_log(f"🚀 Отправлено обновление файла {filename} ({client_ip}).")
            else:
                self.send_response(404); self.end_headers()

    def do_POST(self):
        client_ip = self.client_address[0]
        content_len = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_len)

        # Маршрут первичной привязки нового устройства по PIN-коду
        if self.path == "/pair":
            try:
                req = json.loads(post_data.decode("utf-8"))
                pin = str(req.get("pin", "")).strip()
                dev_name = str(req.get("name", "Phone")).strip()
                sec = load_security()
                if not sec.get("active_pin") or pin != sec["active_pin"]:
                    write_angel_log(f"🚨 Попытка привязки с неверным PIN с адреса {client_ip}!")
                    return
                if len(sec["devices"]) >= sec["max_devices"]:
                    write_angel_log(f"🚨 Отклонена привязка '{dev_name}' ({client_ip}): достигнут лимит устройств ({sec['max_devices']})!")
                    return
                dev_id = "dev_" + secrets.token_hex(4)
                first_token = secrets.token_hex(16)
                sec["devices"][dev_id] = {"name": dev_name, "token": first_token, "prev_token": None, "ip": client_ip}
                sec["active_pin"] = None  # PIN сгорает после привязки
                save_security(sec)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"device_id": dev_id, "token": first_token}).encode("utf-8"))
                write_angel_log(f"✅ Привязано новое устройство: '{dev_name}' (ID: {dev_id}, IP: {client_ip}).")
            except Exception:
                pass
            return

        # Обычный \пуш данных
        ok, next_token = verify_and_rotate_token(self.headers, client_ip)
        if not ok:
            return
        if self.path == "/push":
            try:
                parsed = json.loads(post_data.decode("utf-8"))
                if ("data" in parsed and "__type__" in parsed["data"]) or ("__type__" in parsed):
                    with open(SANDBOX_FILE, "w", encoding="utf-8") as f:
                        json.dump(parsed, f, ensure_ascii=False, indent=4)
                    self.send_response(200)
                    self.send_header("X-Next-Token", next_token)
                    self.end_headers()
                    self.wfile.write(b"OK")
                    write_angel_log(f"📥 Принят пакет данных с телефона ({client_ip}). Ключ обновлён.")
                    send_windows_notification("Синхронизация с телефоном 📱", "Новые задачи получены! Введите \\синхронизировать.")
            except Exception as e:
                write_angel_log(f"❌ Ошибка приёма данных: {e}")

def get_local_ip():
    """Определяет локальный Wi-Fi IP-адрес ноутбука в домашней сети."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

def start_angel_and_sync():
    local_ip = get_local_ip()
    sec = load_security()
    print("\n" + "👼" + "="*20 + " АНГЕЛ-ХРАНИТЕЛЬ И WI-FI СЕРВЕР " + "="*20)
    print(f"  • Адрес сервера: http://{local_ip}:{SYNC_PORT}")
    print(f"  • Лимит устройств: {len(sec['devices'])}/{sec['max_devices']} | Лог: {ANGEL_LOG_FILE}")
    print("  • Команды управления: лимит [N] | пин | устройства | ожидание [N] | стоп ожидание | выход")
    print("="*74)

    threading.Thread(target=guardian_angel_loop, daemon=True).start()
    threading.Thread(target=wait_mode_watchdog_loop, daemon=True).start()
    server = HTTPServer(("0.0.0.0", SYNC_PORT), MobileSyncHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    while True:
        cmd = input("\n[Ангел] Введите команду (лимит N / пин / устройства / ожидание N / выход): ").strip().lower()
        if cmd in ["выход", "exit"]:
            set_windows_keep_awake(False)
            server.server_close()
            break
        elif cmd.startswith("ожидание "):
            parts = cmd.split()
            if len(parts) == 2 and parts[1].isdigit() and int(parts[1]) >= 1:
                n_val = int(parts[1])
                WAIT_STATE["max_misses"] = n_val
                WAIT_STATE["current_misses"] = 0
                WAIT_STATE["last_contact"] = time.time()
                WAIT_STATE["active"] = True
                set_windows_keep_awake(True)
                write_angel_log(f"🛡️ Режим ОЖИДАНИЯ включён (лимит пропусков: {n_val}, интервал: 5 мин). Экран и ПК не уснут.")
            else:
                print("❌ Формат: ожидание [число >= 1], например: ожидание 3")
        elif cmd in ["стоп ожидание", "отмена ожидания"]:
            if WAIT_STATE["active"]:
                WAIT_STATE["active"] = False
                set_windows_keep_awake(False)
                write_angel_log("🔓 Режим ожидания вручную остановлен. Обычный режим сна Windows восстановлен.")
            else:
                print("ℹ️ Режим ожидания сейчас не активен.")
        elif cmd.startswith("лимит ") and cmd.split()[1].isdigit():
            sec = load_security(); sec["max_devices"] = int(cmd.split()[1]); save_security(sec)
            write_angel_log(f"⚙️ Установлен лимит устройств: {sec['max_devices']}")
        elif cmd == "пин":
            sec = load_security(); new_pin = str(secrets.randbelow(9000) + 1000)
            sec["active_pin"] = new_pin; save_security(sec)
            print(f"🔑 Одноразовый PIN для привязки телефона: {new_pin} (введите на телефоне: .привязать \"имя\" {new_pin})")
        elif cmd == "устройства":
            sec = load_security()
            print(f"📱 Подключённые устройства ({len(sec['devices'])}/{sec['max_devices']}):")
            for did, info in sec["devices"].items():
                print(f"  • {info['name']} [ID: {did}] | IP: {info.get('ip')} | Активность: {info.get('last_seen', '—')}")
        elif cmd.startswith("кик "):
            target_id = cmd.split(maxsplit=1)[1].strip()
            sec = load_security()
            if target_id in sec.get("devices", {}):
                removed_name = sec["devices"].pop(target_id)["name"]
                save_security(sec)
                write_angel_log(f"👢 Устройство '{removed_name}' (ID: {target_id}) отключено от сервера.")
            else:
                print("❌ Устройство с таким ID не найдено (проверьте через 'устройства').")

if __name__ == "__main__":
    start_angel_and_sync()