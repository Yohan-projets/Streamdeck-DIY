import serial
import time
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume, IAudioEndpointVolume
from comtypes import CLSCTX_ALL
import psutil
import GPUtil


try:
    import wmi
except Exception:
    wmi = None

########## test du port com #############
import serial.tools.list_ports

def find_arduino_port():
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if ("Arduino" in port.description) or ("Leonardo" in port.description):
            return port.device
    return None

arduino_port = find_arduino_port()

if arduino_port:
    print(f"✅ Arduino détecté sur le port : {arduino_port}")
else:
    print("❌ Aucun Arduino détecté.")
#######################################################

# === CONFIG ===
COM_PORT = arduino_port     # voir au dessus
BAUDRATE = 115200
SEND_INTERVAL = 2.0   # secondes entre chaque envoi
LCD_COLS = 20         # largeur LCD (pour tronquer proprement)
LCD_ROWS = 4          #nombre de ligne

# Codes spéciaux pour Arduino LCD
degree = '@'
arrow_up = '^'
arrow_down = 'v'
space = '$'


# === INIT WMI pour OpenHardwareMonitor (si présent) ===
try:
    w_openhw = wmi.WMI(namespace="root\\OpenHardwareMonitor")
except Exception:
    w_openhw = None





######################## init potentiometre ###########################

# pot 0 -> master
# pot 1+ -> applications
POT_TO_APP = {
    0: ["javaw.exe","RocketLeague.exe","FortniteClient-Win64-Shipping.exe","Call of Duty.exe","FC24.exe","VALORANT-Win64-Shipping.exe","RobloxPlayerBeta.exe","GameProject-Win64-Shipping.exe"],
    1: ["Spotify.exe","firefox.exe","msedge.exe"],
    2: ["Discord.exe"]
}
#(mettre 1,2,3 si master)

SESSION_REFRESH_DELAY = 3.0
LOOP_DELAY = 0.01

###################################################





############ def capteur boutton  #################

# === Fonctions de lecture température / capteurs ===
def get_temp_openhw():
    """Lit la valeur 'CPU Package' depuis OpenHardwareMonitor via WMI."""
    if not w_openhw:
        return None
    try:
        for sensor in w_openhw.Sensor():
            if sensor.SensorType == "Temperature" and "package" in sensor.Name.lower():
                return round(sensor.Value)
    except Exception:
        return None
    return None

def get_temp_wmi():
    """Fallback : tentative via root\\wmi (MSAcpi_ThermalZoneTemperature)."""
    if wmi is None:
        return None
    try:
        c = wmi.WMI(namespace="root\\wmi")
        temps = c.MSAcpi_ThermalZoneTemperature()
        if not temps:
            return None
        t = temps[0].CurrentTemperature
        if t and t > 100:
            celsius = (t / 10.0) - 273.15
            return round(celsius)
        return None
    except Exception:
        return None

def get_temp_psutil():
    """Fallback psutil.sensors_temperatures() si disponible."""
    try:
        st = psutil.sensors_temperatures()
        if not st:
            return None
        for k, entries in st.items():
            for e in entries:
                name = (e.label or "").lower()
                if "cpu" in k.lower() or "core" in name or "package" in name:
                    if e.current:
                        return round(e.current)
    except Exception:
        return None

def get_cpu_temp():
    """Priorité : OpenHardwareMonitor → psutil → WMI."""
    for getter in (get_temp_openhw, get_temp_psutil, get_temp_wmi):
        t = getter()
        if t is not None:
            return t
    return None

# === GPU ===
def get_gpu_info():
    """Retourne (load_percent, temp_C) du premier GPU détecté (GPUtil)."""
    try:
        gpus = GPUtil.getGPUs()
        if not gpus:
            return None, None
        gpu = gpus[0]
        load = int(gpu.load * 100)
        temp = int(gpu.temperature)
        return load, temp
    except Exception:
        return None, None

# === Réseau (débit instantané) ===
prev_net = psutil.net_io_counters()
prev_time = time.time()

def get_network_speed():
    """Retourne (sent_bytes_per_s, recv_bytes_per_s)."""
    global prev_net, prev_time
    current_net = psutil.net_io_counters()
    current_time = time.time()
    elapsed = current_time - prev_time
    if elapsed <= 0:
        return 0, 0
    sent_per_s = (current_net.bytes_sent - prev_net.bytes_sent) / elapsed
    recv_per_s = (current_net.bytes_recv - prev_net.bytes_recv) / elapsed
    prev_net = current_net
    prev_time = current_time
    return sent_per_s, recv_per_s

def format_speed(bps):
    """Formate bytes/s en B/s, KB/s ou MB/s lisible."""
    if bps < 1024:
        return f"{bps:.0f}B/s"
    elif bps < 1024**2:
        return f"{bps/1024:.1f}KB/s"
    else:
        return f"{bps/1024**2:.1f}MB/s"

# === Helpers pour le LCD ===
def sanitize_for_lcd(s):
    """Nettoie la chaîne (supprime retours lignes) et tronque sur LCD_COLS."""
    if s is None:
        s = ""
    s = str(s).replace('\r', ' ').replace('\n', ' ')
    # coupe sur LCD_COLS et enlève espaces finaux
    if len(s) > LCD_COLS:
        return s[:LCD_COLS]
    return s.ljust(LCD_COLS)  # pad pour affichage propre si tu veux

def build_payload(lines):
    """
    Prend une liste de 4 lignes (ou moins) et crée la payload
    STATS:line1|line2|line3|line4\n  (chaque ligne <= LCD_COLS)
    """
    # s'assurer d'avoir exactement LCD_ROWS éléments
    out = []
    for i in range(LCD_ROWS):
        if i < len(lines):
            out.append(sanitize_for_lcd(lines[i]))
        else:
            out.append(" " * LCD_COLS)
    return "STATS:" + "|".join(out) + "\n"




############# def potentiometre #########

def read_pots(ser):
    line = ser.readline().decode(errors="ignore").strip()
    if not line:
        return None
    try:
        vals = [int(v) for v in line.split(";")]
        return [max(0.0, min(1.0, v / 1023)) for v in vals]
    except:
        return None

# =====================
# MASTER VOLUME
# =====================
#devices = AudioUtilities.GetSpeakers()
#interface = devices.Activate(
#    IAudioEndpointVolume._iid_, CLSCTX_ALL, None
#)
#master_volume = interface.QueryInterface(IAudioEndpointVolume)

# =====================
# STATE
# =====================
sessions = {}
last_refresh = 0

print("Controle volume V1 demarre...")

######################################




# === BOUCLE PRINCIPALE ===
def main():
    global last_refresh, sessions

    last_lcd_send = 0  # timer LCD

    # ouverture port série
    try:
        ser = serial.Serial(COM_PORT, BAUDRATE, timeout=1)
    except Exception as e:
        print(f"Erreur ouverture port {COM_PORT}: {e}")
        return

    print(f"[OK] Port {COM_PORT} ouvert à {BAUDRATE} bauds.")
    time.sleep(0.01)

    try:
        while True:

            #######################
            pots = read_pots(ser)
            if pots is not None:
                print(pots)  # debug

                # ---- Rafraîchir sessions apps toutes les 2s
                now = time.time()
                if now - last_refresh > SESSION_REFRESH_DELAY:
                    sessions = {}
                    all_sessions = AudioUtilities.GetAllSessions()
                    for s in all_sessions:
                        if s.Process:
                            sessions[s.Process.name()] = s._ctl.QueryInterface(ISimpleAudioVolume)
                    last_refresh = now

                # ---- Autres pots -> applications
                for pot_index, app_list in POT_TO_APP.items():
                    if pot_index >= len(pots):
                        continue
                    vol = pots[pot_index]
                    for app_name in app_list:
                        if app_name not in sessions:
                            continue
                        sessions[app_name].SetMasterVolume(vol, None)
            ####################################

            # ===== LCD / STATS : UNIQUEMENT SUR TIMER =====
            now = time.time()
            if now - last_lcd_send >= SEND_INTERVAL:
                last_lcd_send = now

                cpu_percent = psutil.cpu_percent(interval=None)
                ram_percent = psutil.virtual_memory().percent
                cpu_temp = get_cpu_temp()
                cpu_temp_str = f"{cpu_temp}" if cpu_temp is not None else "N/A"

                gpu_load, gpu_temp = get_gpu_info()
                gpu_load = int(gpu_load) if gpu_load is not None else 0
                gpu_temp_str = f"{gpu_temp}" if gpu_temp is not None else "N/A"

                up_bps, down_bps = get_network_speed()
                current_time = time.strftime("%H:%M")

                l1 = f"CPU:{int(cpu_percent)}% {space}{cpu_temp_str}{degree}"[:20]
                l2 = f"GPU:{gpu_load}% {space}{gpu_temp_str}{degree} {space}{current_time}"[:20]
                l3 = f"RAM:{int(ram_percent)}%"[:20]
                l4 = f"{arrow_up}:{format_speed(up_bps)} {arrow_down}:{format_speed(down_bps)}"[:20]

                print("Console ->")
                print(l1)
                print(l2)
                print(l3)
                print(l4)
                print("-" * 30)

                payload = build_payload([l1, l2, l3, l4])
                try:
                    ser.write(payload.encode("utf-8"))
                    ser.flush()
                except Exception as e:
                    print("Erreur écriture série:", e)
                    break

            # boucle rapide → lecture fluide des potentiomètres
            time.sleep(0.001)

    except KeyboardInterrupt:
        print("Arrêt manuel demandé.")
    finally:
        ser.close()
        print("Port série fermé.")

if __name__ == "__main__": 
    main()
