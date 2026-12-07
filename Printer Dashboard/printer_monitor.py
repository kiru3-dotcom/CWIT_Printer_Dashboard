from datetime import datetime
import socket
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Colombo")
CHECK_PORT = 10443
TIMEOUT_SECONDS = 1.5

PRINTERS = [
    {"name": "POB 1st Floor (Old Printer)", "ip": "10.170.79.199", "url": "https://10.170.79.199:10443/#/login"},
    {"name": "POB 1st Floor (New Printer)", "ip": "10.170.79.198", "url": "https://10.170.79.198:10443/#/device"},
    {"name": "POB - 2nd Floor", "ip": "10.170.80.70", "url": "https://10.170.80.70:10443/#/device"},
    {"name": "POB Ground Floor", "ip": "10.170.79.70", "url": "https://10.170.79.70:10443/#/login"},
    {"name": "Pass Office", "ip": "10.170.81.131", "url": "https://10.170.81.131:10443/#/device"},
    {"name": "Site Office", "ip": "10.170.91.130", "url": "https://10.170.91.130:10443/#/device"},
    {"name": "In-Gate", "ip": "10.170.95.130", "url": "https://10.170.95.130:10443/#/device"},
    {"name": "Out-Gate", "ip": "172.31.53.69", "url": "https://172.31.53.69:10443/#/device"},
    {"name": "Workshop Printer", "ip": "10.170.87.130", "url": "https://10.170.87.130:10443/#/device"},
]


def is_printer_on(ip: str, port: int = CHECK_PORT, timeout: float = TIMEOUT_SECONDS) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def scan_all_printers():
    results = []
    for printer in PRINTERS:
        now = datetime.now(TZ)
        online = is_printer_on(printer["ip"])
        results.append({
            "name": printer["name"],
            "ip": printer["ip"],
            "url": printer["url"],
            "status": "ON" if online else "OFF",
            "last_checked_date": now.strftime("%Y-%m-%d"),
            "last_checked_time": now.strftime("%I:%M:%S %p"),
        })
    return results
