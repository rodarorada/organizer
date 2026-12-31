import os
import sys
import time
import json
import shutil
import urllib.request

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(os.path.expanduser("~"), "MyOrganizer_Mobile")
CONFIG_FILE = os.path.join(APP_DIR, "mobile_config.json")
SYNC_PORT = 8765

def load_cfg():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_cfg(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=4)
    except Exception:
        pass

def run_update():
    print("\n🔄 [UPDATER] Ожидание завершения работы мобильного органайзера...")
    time.sleep(1.2)

    cfg = load_cfg()
    server_ip = cfg.get("server_ip", "192.168.1.100")
    dev_id = cfg.get("device_id", "")
    token = cfg.get("rolling_token", "")

    files_to_update = ["mobile_organizer.py", "repair_and_health.py", "context_engine.py"]
    updated_count = 0

    print(f"📡 [UPDATER] Подключение к серверу {server_ip}:{SYNC_PORT}...")
    for fname in files_to_update:
        url = f"http://{server_ip}:{SYNC_PORT}/code/{fname}"
        target_path = os.path.join(CURRENT_DIR, fname)
        headers = {
            "X-Device-ID": dev_id,
            "X-Rolling-Token": token
        }
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=6) as resp:
                if resp.status == 200:
                    next_tok = resp.headers.get("X-Next-Token")
                    if next_tok:
                        token = next_tok
                        cfg["rolling_token"] = token
                        save_cfg(cfg)

                    new_code = resp.read()
                    if os.path.exists(target_path):
                        shutil.copy2(target_path, target_path + ".bak")

                    with open(target_path, "wb") as f:
                        f.write(new_code)
                        f.flush()
                        os.fsync(f.fileno())

                    print(f"  ✅ Файл навсегда перезаписан на диске: {fname}")
                    updated_count += 1
        except Exception as e:
            print(f"  ⚠️ Не удалось обновить {fname}: {e}")

    print(f"\n✨ [UPDATER] Обновлено файлов: {updated_count}. Запускаем обновлённый органайзер...")
    time.sleep(1)
    main_script = os.path.join(CURRENT_DIR, "mobile_organizer.py")
    os.execv(sys.executable, [sys.executable, main_script])

if __name__ == "__main__":
    run_update()