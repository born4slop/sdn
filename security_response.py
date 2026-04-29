# security_response.py
import subprocess
import time

def run_cmd(cmd):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return result.stdout.strip()

def block_host():
    print("[*] Ищем контейнер sdn-controller...")
    # Находим ID контейнера контроллера (GNS3 обычно дает им имена с uuid, 
    # но мы можем найти по образу faucet/faucet)
    container_id = run_cmd("docker ps -q --filter ancestor=faucet/faucet:latest")
    
    if not container_id:
        print("[!] Контейнер Faucet не найден! Стенд запущен?")
        return

    # Берем первый попавшийся, если их несколько
    container_id = container_id.split('\n')[0]
    print(f"[+] Найден контроллер: {container_id[:8]}")

    print("[*] Модифицируем faucet.yaml (Блокируем порт 3 на OVS-1)...")
    # Используем sed внутри контейнера, чтобы отключить интерфейс 3
    # Ищем строку '3:' и добавляем под ней 'enabled: False'
    # Внимание: путь к конфигу в контейнере Faucet обычно /etc/faucet/faucet.yaml
    
    sed_command = r"sed -i '/3:/!b;n;a\        enabled: False' /etc/faucet/faucet.yaml"
    subprocess.run(f"docker exec {container_id} {sed_command}", shell=True)

    print("[*] Отправляем сигнал SIGHUP для перезагрузки правил...")
    # В Alpine/Docker PID 1 - это сам процесс Faucet
    subprocess.run(f"docker exec {container_id} kill -HUP 1", shell=True)
    
    print("[+] Реакция на инцидент завершена! Порт заблокирован.")

if __name__ == "__main__":
    block_host()