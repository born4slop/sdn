import subprocess
import time
from gns3fy import Gns3Connector, Project
import os

GNS3_SERVER = "http://localhost:3080"
PROJECT_NAME = "SDN_Lab"

IMAGES = {
    "SDN-Host": {"pull_cmd": "docker pull alpine:latest", "tag": "alpine:latest", "adapters": 1, "icon": ":/symbols/classic/computer.svg"},
    
    "SDN-Web": {"build_cmd": "docker build -t sdn-web:latest -f docker/Dockerfile.web .", "tag": "sdn-web:latest", "adapters": 1, "icon": ":/symbols/classic/server.svg"},
    
    "SDN-Router": {"build_cmd": "docker build -t sdn-router:latest -f docker/Dockerfile.router .", "tag": "sdn-router:latest", "adapters": 3, "icon": ":/symbols/classic/router.svg"},

    "SDN-HAProxy": {"build_cmd": "docker build -t sdn-haproxy:latest -f docker/Dockerfile.haproxy .", "tag": "sdn-haproxy:latest", "adapters": 1, "icon": ":/symbols/classic/load_balancer.svg"},
    
    "SDN-Controller": {"build_cmd": "docker build -t sdn-faucet:latest -f docker/Dockerfile.faucet .", "tag": "sdn-faucet:latest", "adapters": 2, "icon": ":/symbols/classic/server.svg"},
}
def push_configs(project):
    config_map = {
        "router": [
            ("router.interfaces", "/etc/network/interfaces")
        ],
        "host1": [
            ("host1.interfaces", "/etc/network/interfaces")
        ],
        "host2": [
            ("host2.interfaces", "/etc/network/interfaces")
        ],
        "web-server-1": [
            ("web1.interfaces", "/etc/network/interfaces")
        ],
        "web-server-2": [
            ("web2.interfaces", "/etc/network/interfaces")
        ],
        "haproxy": [
            ("haproxy.interfaces", "/etc/network/interfaces")
        ],
        "sdn-controller": [
            ("controller.interfaces", "/etc/network/interfaces"),
        ]
    }

    for node_name, file_mappings in config_map.items():
        print(f"\n[*] Настройка узла: {node_name}")
        
        try:
            node = project.get_node(node_name)
        except Exception as e:
            print(f"[!] Не удалось найти ноду {node_name}: {e}")
            continue
        
        for local_file, dest_path in file_mappings:
            file_path = os.path.join("config", local_file)
            if not os.path.exists(file_path):
                print(f"    [!] Файл {file_path} не найден, пропускаем...")
                continue

            try:
                with open(file_path, "r") as f:
                    content = f.read()
                dest_dir = os.path.dirname(dest_path)
                node.write_file(dest_path, content)
                
                print(f"    [+] {local_file} -> {dest_path}")
                
            except Exception as e:
                print(f"    [!] Ошибка при загрузке {local_file} для {node_name}: {e}")
        
        print(f"[+] Конфигурация {node_name} завершена")

def image_exists(tag):
    cmd = ["docker", "inspect", "--type=image", tag]
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode == 0

def build_and_load():
    print("=== [1] Сборка и загрузка образов ===")
    for name, info in IMAGES.items():
        tag = info["tag"]
        if "pull_cmd" in info:
            if image_exists(tag):
                print(f"[=] Образ {tag} уже есть, пропускаем...")
                continue

            print(f"[*] Пуллим внешний образ {name} ({info['tag']})...")
            subprocess.run(info["pull_cmd"], shell=True, check=True)
        elif "build_cmd" in info:
            print(f"[*] Собираем {name} из Dockerfile...")
            subprocess.run(info["build_cmd"], shell=True, check=True)
    print("[+] Все образы готовы!\n")

def setup_lab():
    server = Gns3Connector(GNS3_SERVER)
    print("=== [2] Подготовка GNS3 Проекта ===")
    
    project = Project(name=PROJECT_NAME, connector=server)
    try:
        project.get()
        print(f"[*] Проект '{PROJECT_NAME}' существует. Пересоздаем...")
        project.delete()
        time.sleep(1)
    except Exception:
        pass

    project = Project(name=PROJECT_NAME, connector=server)
    project.create()
    project.open()

    print("\n=== [3] Регистрация шаблонов ===")
    existing_templates = [t['name'] for t in server.get_templates()]
    for name, info in IMAGES.items():
        print(f"[*] Шаблон {name} уже загружен, удаляем старый")
        if name in existing_templates:
            server.delete_template(name=name)

        print(f"[*] Регистрируем шаблон: {name}")
        server.create_template(
            name=name,
            template_type="docker",
            image=info["tag"],
            adapters=info["adapters"],
            category="guest",
            symbol=info["icon"]
        )

    print("\n=== [4] Размещение узлов ===")
    nat = project.create_node(name="internet", template="NAT", x=-50, y=-350)
    
    router = project.create_node(name="router", template="SDN-Router", x=0, y=-200)
    
    ovs1 = project.create_node(name="OVS-1", template="Open vSwitch", x=-200, y=-100)
    ovs_dmz = project.create_node(name="OVS-DMZ", template="Open vSwitch", x=200, y=-100)
    
    sdn = project.create_node(name="sdn-controller", template="SDN-Controller", x=0, y=0)
    
    host1 = project.create_node(name="host1", template="SDN-Host", x=-300, y=100)
    host2 = project.create_node(name="host2", template="SDN-Host", x=-100, y=100)
    
    web1 = project.create_node(name="web-server-1", template="SDN-Web", x=100, y=100)
    web2 = project.create_node(name="web-server-2", template="SDN-Web", x=300, y=100)

    haproxy = project.create_node(name="haproxy", template="SDN-HAProxy", x=200, y=100)

    sniffer = project.create_node(name="sniffer", template="SDN-Host", x=-400, y=-100)
    

    print("\n=== [5] Соединение узлов ===")
    project.create_link("internet", "nat0", "router", "eth0")
    
    project.create_link("router", "eth1", "OVS-1", "eth0")
    project.create_link("router", "eth2", "OVS-DMZ", "eth0")
    
    project.create_link("sdn-controller", "eth0", "OVS-1", "eth1")
    project.create_link("sdn-controller", "eth1", "OVS-DMZ", "eth1")
    
    project.create_link("host1", "eth0", "OVS-1", "eth2")
    project.create_link("host2", "eth0", "OVS-1", "eth3")
    
    project.create_link("web-server-1", "eth0", "OVS-DMZ", "eth2")
    project.create_link("web-server-2", "eth0", "OVS-DMZ", "eth3")

    project.create_link("haproxy", "eth0", "OVS-DMZ", "eth4")

    project.create_link("sniffer", "eth0", "OVS-1", "eth4")

    print("\n=== [5.5] Загрузка конфигурационных файлов ===")
    push_configs(project)

    print("\n=== [6] Запуск стенда ===")
    # старт веб нод вперед балансировщика иначе проблемы с определением доступности серверов
    (project.get_node(name="web-server-1")).start()
    (project.get_node(name="web-server-2")).start()
    project.start_nodes()
    print("[+] Готово! ")

    print("=== [7] Конфигурация OVS ===")

    controller_node = project.get_node("sdn-controller")

    configs = {
        "sniffer":["ip link set eth0 up"],
        "OVS-1": [
            "ovs-vsctl --if-exists del-br br0", 
            "ip addr add 10.0.1.2/24 dev eth1",
            "ip link set eth1 up",
            "ovs-vsctl add-br br0",             
            "ovs-vsctl set bridge br0 protocols=OpenFlow13",
            "ovs-vsctl set bridge br0 other-config:datapath-id=0000000000000001",
            "ovs-vsctl set-controller br0 tcp:10.0.1.1:6653",
            "ovs-vsctl add-port br0 eth0 -- set Interface eth0 ofport_request=1",
            "ovs-vsctl add-port br0 eth2 -- set Interface eth2 ofport_request=2",
            "ovs-vsctl add-port br0 eth3 -- set Interface eth3 ofport_request=3",
            "ovs-vsctl add-port br0 eth4 -- set Interface eth3 ofport_request=4",
        ],
        "OVS-DMZ": [
            "ovs-vsctl --if-exists del-br br0",
            "ip addr add 10.0.2.2/24 dev eth1",
            "ip link set eth1 up",
            "ovs-vsctl add-br br0",
            "ovs-vsctl set bridge br0 protocols=OpenFlow13",
            "ovs-vsctl set bridge br0 other-config:datapath-id=0000000000000002",
            "ovs-vsctl set-controller br0 tcp:10.0.2.1:6653",
            "ovs-vsctl add-port br0 eth0 -- set Interface eth0 ofport_request=1",
            "ovs-vsctl add-port br0 eth2 -- set Interface eth2 ofport_request=2",
            "ovs-vsctl add-port br0 eth3 -- set Interface eth3 ofport_request=3",
            "ovs-vsctl add-port br0 eth4 -- set Interface eth4 ofport_request=4"
        ]
    }

    for node_name, commands in configs.items():
        node = project.get_node(node_name)
        container_id = node.properties.get("container_id")
        
        if not container_id:
            print(f"[!] Не удалось найти container_id для {node_name}")
            continue

        print(f"[*] Конфигурируем {node_name} (ID: {container_id[:8]})...")
        for cmd in commands:
            subprocess.run(
                f"docker exec {container_id} {cmd}", 
                shell=True, 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL
            )
        print(f"[+] {node_name} успешно настроен!")

if __name__ == "__main__":
    build_and_load()
    setup_lab()