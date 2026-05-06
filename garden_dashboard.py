import time
import threading
import json
import board
import busio
import RPi.GPIO as GPIO
import requests
import qrcode
import io
import base64
import nano_lib_py
import signal
import sys
from datetime import datetime, date, timedelta
from flask import Flask, jsonify, render_template_string
from PIL import Image, ImageDraw
import adafruit_ssd1306
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn
from rpi_ws281x import PixelStrip, Color

LED_NUM = 300
LED_PIN = 18
NANO_BLUE = (0, 0, 255)
NANO_GREEN = (0, 255, 0)
led_strip = PixelStrip(LED_NUM, LED_PIN, 800000, 10, False, 76, 0)
led_strip.begin()
for i in range(LED_NUM):
    led_strip.setPixelColor(i, Color(0,0,0))
led_strip.show()

FEEDER_LED_NUM = 90
FEEDER_LED_PIN = 13
NANO_ORANGE = (255, 80, 0)
feeder_strip = PixelStrip(FEEDER_LED_NUM, FEEDER_LED_PIN, 800000, 10, False, 76, 1)
feeder_strip.begin()
for i in range(FEEDER_LED_NUM):
    feeder_strip.setPixelColor(i, Color(0,0,0))
feeder_strip.show()
# Warm up strip
for i in range(LED_NUM):
    led_strip.setPixelColor(i, Color(0,0,0))
led_strip.show()
time.sleep(0.1)
led_lock = threading.Lock()
seen_hashes = set()
cached_work = {}  # {hash: work_value}

def precache_work_bg(frontier_hash):
    """Background thread: pre-compute work for next receive."""
    if frontier_hash in cached_work:
        return
    print(f"  [precache] Starting for {frontier_hash[:12]}...")
    WORK_SERVERS = [
        "https://rainstorm.city/api",
        "https://rpc.nano.to",
    ]
    for server in WORK_SERVERS:
        try:
            result = rpc_call(server, {
                "action": "work_generate",
                "hash": frontier_hash,
                "difficulty": "fffffe0000000000"
            })
            if "work" in result:
                cached_work[frontier_hash] = result["work"]
                print(f"  [precache] Done via {server}")
                return
        except:
            continue
    try:
        w = nano_lib_py.solve_work(frontier_hash, difficulty="fffffe0000000000")
        cached_work[frontier_hash] = w
        print(f"  [precache] Done locally")
    except Exception as e:
        print(f"  [precache] Failed: {e}")

def clear_strip():
    """Force all LEDs off — both strips."""
    try:
        for i in range(LED_NUM):
            led_strip.setPixelColor(i, Color(0, 0, 0))
        led_strip.show()
    except:
        pass
    try:
        for i in range(FEEDER_LED_NUM):
            feeder_strip.setPixelColor(i, Color(0, 0, 0))
        feeder_strip.show()
    except:
        pass

def cleanup_and_exit(sig=None, frame=None):
    """Clean shutdown — LEDs off, GPIO clean."""
    print("\nShutting down — turning off LEDs...")
    clear_strip()
    time.sleep(0.2)
    try:
        GPIO.cleanup()
    except:
        pass
    sys.exit(0)

signal.signal(signal.SIGINT, cleanup_and_exit)
signal.signal(signal.SIGTERM, cleanup_and_exit)

def feeder_light_show(blue_duration=2, pause=1, wave_duration=5):
    def run():
        if not led_lock.acquire(blocking=False):
            return
        try:
            for i in range(FEEDER_LED_NUM):
                feeder_strip.setPixelColor(i, Color(NANO_BLUE[0], NANO_BLUE[1], NANO_BLUE[2]))
            feeder_strip.show()
            time.sleep(blue_duration)
            for i in range(FEEDER_LED_NUM):
                feeder_strip.setPixelColor(i, Color(0,0,0))
            feeder_strip.show()
            time.sleep(pause)
            start = time.time()
            while time.time() - start < wave_duration:
                for offset in range(20):
                    if time.time() - start >= wave_duration:
                        break
                    for i in range(FEEDER_LED_NUM):
                        wave = (i + offset) % 20
                        brightness = (wave / 10.0) if wave < 10 else ((20 - wave) / 10.0)
                        feeder_strip.setPixelColor(i, Color(
                            int(NANO_GREEN[0] * brightness),
                            int(NANO_GREEN[1] * brightness),
                            int(NANO_GREEN[2] * brightness)
                        ))
                    feeder_strip.show()
                    time.sleep(0.03)
            for i in range(FEEDER_LED_NUM):
                feeder_strip.setPixelColor(i, Color(0,0,0))
            feeder_strip.show()
        except Exception as e:
            print(f"  Feeder LED error: {e}")
        finally:
            try:
                led_lock.release()
            except:
                pass
    threading.Thread(target=run, daemon=True).start()

def donation_light_show(blue_duration=2, pause=1, wave_duration=5):
    def run():
        try:
            for i in range(LED_NUM):
                led_strip.setPixelColor(i, Color(NANO_BLUE[0], NANO_BLUE[1], NANO_BLUE[2]))
            led_strip.show()
            time.sleep(blue_duration)
            clear_strip()
            time.sleep(pause)
            start = time.time()
            while time.time() - start < wave_duration:
                for offset in range(20):
                    if time.time() - start >= wave_duration:
                        break
                    for i in range(LED_NUM):
                        wave = (i + offset) % 20
                        brightness = (wave / 10.0) if wave < 10 else ((20 - wave) / 10.0)
                        led_strip.setPixelColor(i, Color(
                            int(NANO_ORANGE[0] * brightness),
                            int(NANO_ORANGE[1] * brightness),
                            int(NANO_ORANGE[2] * brightness)
                        ))
                    led_strip.show()
                    time.sleep(0.03)
            clear_strip()
        except Exception as e:
            print(f"  Bed LED error: {e}")
    threading.Thread(target=run, daemon=True).start()

def water_wave(duration=5):
    def run():
        if not led_lock.acquire(blocking=False):
            return
        try:
            start = time.time()
            while time.time() - start < duration:
                for offset in range(20):
                    if time.time() - start >= duration:
                        break
                    for i in range(LED_NUM):
                        wave = (i + offset) % 20
                        brightness = (wave / 10.0) if wave < 10 else ((20 - wave) / 10.0)
                        led_strip.setPixelColor(i, Color(
                            int(NANO_BLUE[0] * brightness),
                            int(NANO_BLUE[1] * brightness),
                            int(NANO_BLUE[2] * brightness)
                        ))
                    led_strip.show()
                    time.sleep(0.03)
            clear_strip()
        except Exception as e:
            print(f"  Bed LED error: {e}")
    threading.Thread(target=run, daemon=True).start()

# --- Config ---
RELAY_PIN = 4
FLOW_PIN = 27
NANO_ADDRESS = "nano_3j7fu15do15jyq7qokwje5je175e6aiuaxiaza1duayzbgjk4zhneehqdp7o"
RPC_URL = "https://app.natrium.io/api"
WORK_URL = "https://rainstorm.city/api"
LAT = 37.5407
LON = -77.4360
DRY = 17472
WET = 6462
MOISTURE_THRESHOLD = 40
RAIN_THRESHOLD = 50
NANO_PER_GALLON = 0.1
SOAK_ON = 180
SOAK_PAUSE = 600
MAX_CYCLES = 4
MOISTURE_TARGET = 60
COOLDOWN = 7200
SPECTACLE_DRIP = 3
SERVO_PIN = 12

# --- Growth Stage Config ---
PLANT_DATE = date(2026, 4, 1)
GROWTH_STAGES = [
    {"name": "Seedling", "days": 14},
    {"name": "Vegetative Growth", "days": 30},
    {"name": "Head Formation", "days": 25},
    {"name": "Mature / Harvest Ready", "days": 0},
]
TOTAL_GROW_DAYS = sum(s["days"] for s in GROWTH_STAGES[:-1])

# --- Nano Keys ---
import os
SEED_FILE = os.environ.get("NANOGROVE_SEED_FILE", "/home/jphuber/garden_seed.txt")
seed = open(SEED_FILE).read().strip()
kp = nano_lib_py.generate_account_key_pair(seed, 0)

# --- GPIO ---
GPIO.setmode(GPIO.BCM)
GPIO.setup(RELAY_PIN, GPIO.OUT)
GPIO.output(RELAY_PIN, GPIO.LOW)
GPIO.setup(FLOW_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(SERVO_PIN, GPIO.OUT)
servo_pwm = GPIO.PWM(SERVO_PIN, 50)
servo_pwm.start(0)
servo_direction = True
last_flow_state = GPIO.input(FLOW_PIN)

# --- I2C ---
i2c = busio.I2C(board.SCL, board.SDA)
oled = adafruit_ssd1306.SSD1306_I2C(128, 32, i2c)
ads = ADS.ADS1115(i2c)
chan = AnalogIn(ads, 0)

# --- QR Code ---
def generate_qr():
    qr = qrcode.make(f"nano:{NANO_ADDRESS}")
    buf = io.BytesIO()
    qr.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()

QR_BASE64 = generate_qr()

# --- Load treasury from blockchain ---
def get_onchain_balance():
    """Read actual Nano balance from the blockchain on startup."""
    try:
        result = rpc_call(RPC_URL, {
            "action": "account_info",
            "account": NANO_ADDRESS
        })
        if "error" in result:
            print("  Account not opened yet — treasury starts at 0")
            return 0.0
        balance = int(result["balance"]) / (10 ** 30)
        print(f"  On-chain balance: {balance:.6f} Nano")
        return balance
    except Exception as e:
        print(f"  Could not read balance: {e} — treasury starts at 0")
        return 0.0

def rpc_call(url, data):
    r = requests.post(url, json=data, timeout=30)
    return r.json()

# --- Shared State ---
state = {
    "moisture": 0,
    "rain_chance": 0,
    "treasury_nano": 0.0,
    "total_gallons": 0.0,
    "status": "Starting...",
    "last_donation": None,
    "donations": [],
    "watering_log": [],
    "watering": False
}
last_weather_check = 0
last_tx_hash = None
last_soak_complete = 0
soak_in_progress = False

def moisture_percent(raw):
    pct = (DRY - raw) / (DRY - WET) * 100
    return max(0, min(100, pct))

def oled_display(line1, line2="", line3=""):
    image = Image.new("1", (128, 32))
    draw = ImageDraw.Draw(image)
    draw.text((0, 0), line1, fill=255)
    draw.text((0, 11), line2, fill=255)
    draw.text((0, 21), line3, fill=255)
    oled.image(image)
    oled.show()

_flow_counter = {"pulses": 0}

def _flow_callback(channel):
    _flow_counter["pulses"] += 1

def count_flow(duration):
    pulses_start = _flow_counter["pulses"]
    baseline_gallons = state["total_gallons"]
    end_time = time.time() + duration
    next_update = time.time() + 1
    next_print = time.time() + 5
    try:
        GPIO.add_event_detect(FLOW_PIN, GPIO.FALLING, callback=_flow_callback, bouncetime=2)
    except RuntimeError:
        pass  # already added
    while time.time() < end_time:
        time.sleep(0.5)
        now = time.time()
        pulses = _flow_counter["pulses"] - pulses_start
        if now >= next_update:
            state["total_gallons"] = baseline_gallons + (pulses / 450) * 0.264172
            next_update = now + 1
        if now >= next_print:
            print(f'    flow: {pulses} pulses so far ({(pulses/450)*0.264172:.4f} gal)')
            next_print = now + 5
    try:
        GPIO.remove_event_detect(FLOW_PIN)
    except:
        pass
    pulses = _flow_counter["pulses"] - pulses_start
    gallons = (pulses / 450) * 0.264172
    state["total_gallons"] = baseline_gallons + gallons
    return gallons

def check_weather():
    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={LAT}&longitude={LON}"
            f"&hourly=precipitation_probability"
            f"&forecast_days=2"
            f"&timezone=America%2FNew_York"
        )
        data = requests.get(url, timeout=10).json()
        probs = data["hourly"]["precipitation_probability"]
        times = data["hourly"]["time"]
        current_hour = datetime.now().strftime("%Y-%m-%dT%H:00")
        start = 0
        for i, t in enumerate(times):
            if t == current_hour:
                start = i
                break
        return max(probs[start:start + 6])
    except:
        return 0

def auto_receive():
    """Check for pending transactions and receive them on-chain."""
    try:
        result = rpc_call(RPC_URL, {
            "action": "receivable",
            "account": NANO_ADDRESS,
            "count": "10",
            "source": "true"
        })
        blocks = result.get("blocks", {})
        if not blocks or blocks == "":
            return

        for block_hash, info in blocks.items():
            if block_hash in seen_hashes:
                continue
            seen_hashes.add(block_hash)
            amount = info if isinstance(info, str) else info.get("amount", "0")
            nano_amount = int(amount) / (10 ** 30)
            print(f"  Receivable: {nano_amount:.6f} Nano")
            state["treasury_nano"] += nano_amount
            timestamp = datetime.now().strftime("%H:%M:%S")
            state["last_donation"] = f"+{nano_amount:.6f} Nano"
            state["donations"].insert(0, {"amount": nano_amount, "time": timestamp})
            state["donations"] = state["donations"][:20]
            print(f"  ** NEW DONATION: +{nano_amount:.6f} Nano! **")
            if nano_amount >= 0.1:
                delayed_dispense()
                donation_light_show()
                feeder_light_show()
                # Spectacle drip for livestream
                GPIO.output(RELAY_PIN, GPIO.HIGH)
                time.sleep(SPECTACLE_DRIP)
                GPIO.output(RELAY_PIN, GPIO.LOW)

            try:
                acct_info = rpc_call(RPC_URL, {
                    "action": "account_info",
                    "account": NANO_ADDRESS,
                    "representative": "true"
                })

                if "error" in acct_info:
                    previous = "0" * 64
                    representative = "nano_3t6k35gi95xu6tergt6p69ck76ogmitqw8dgxnkqpbgiewrwnmt9tkr1pod"
                    balance = int(amount)
                    work_hash = nano_lib_py.get_account_public_key(account_id=NANO_ADDRESS)
                else:
                    previous = acct_info["frontier"]
                    representative = acct_info.get("representative", "nano_3t6k35gi95xu6tergt6p69ck76ogmitqw8dgxnkqpbgiewrwnmt9tkr1pod")
                    balance = int(acct_info["balance"]) + int(amount)
                    work_hash = previous

                WORK_SERVERS = [
                    "https://rainstorm.city/api",
                    "https://rpc.nano.to",
                ]

                work_result = None
                if work_hash in cached_work:
                    work_result = {"work": cached_work.pop(work_hash)}
                    print(f"  Using pre-cached work!")
                for server in (WORK_SERVERS if "work" not in (work_result or {}) else []):
                    try:
                        work_result = rpc_call(server, {
                            "action": "work_generate",
                            "hash": work_hash,
                            "difficulty": "fffffe0000000000"
                        })
                        print(f"  Server {server} returned: {work_result}")
                        if "work" in work_result:
                            break
                    except Exception as e:
                        print(f"  Work error ({server}): {e}")
                        continue

                if not work_result or "work" not in work_result:
                    print(f"  Remote work failed, solving locally (~23s)...")
                    local_work = nano_lib_py.solve_work(work_hash, difficulty="fffffe0000000000")
                    work_result = {"work": local_work}
                    print(f"  Local work done: {local_work}")

                block = nano_lib_py.Block(
                    block_type="state",
                    account=NANO_ADDRESS,
                    representative=representative,
                    previous=previous,
                    balance=balance,
                    link=block_hash
                )

                block.sign(kp.private)
                block.work = work_result["work"]

                block_dict = json.loads(block.json())

                proc_result = rpc_call(RPC_URL, {
                    "action": "process",
                    "json_block": "true",
                    "subtype": "receive",
                    "block": block_dict
                })

                if "hash" in proc_result:
                    print(f"  Auto-received {nano_amount:.6f} Nano!")
                    # Pre-cache work for new frontier
                    new_frontier = proc_result["hash"]
                    threading.Thread(target=precache_work_bg, args=(new_frontier,), daemon=True).start()
                else:
                    print(f"  Receive error: {proc_result}")

            except Exception as e:
                print(f"  Receive failed: {e}")

    except Exception as e:
        print(f"  Pending check failed: {e}")

def auto_receive_loop():
    """Runs auto_receive every 2 seconds."""
    while True:
        try:
            auto_receive()
        except Exception as e:
            print(f"  Auto-receive error: {e}")
        time.sleep(2)

def dispense_seed():
    servo_pwm.ChangeDutyCycle(7.5)
    time.sleep(0.5)
    servo_pwm.ChangeDutyCycle(2.5)
    time.sleep(0.5)
    servo_pwm.ChangeDutyCycle(0)
    print("  >> Seed dispensed!")
    try:
        with open("/home/jphuber/.dispenser_triggers.txt", "r") as f:
            n = int(f.read().strip())
    except:
        n = 0
    with open("/home/jphuber/.dispenser_triggers.txt", "w") as f:
        f.write(str(n + 1))

def delayed_dispense(delay=3):
    def run():
        time.sleep(delay)
        dispense_seed()
    threading.Thread(target=run, daemon=True).start()

def check_nano():
    global last_tx_hash

    # Check history for new donations
    try:
        result = rpc_call(RPC_URL, {
            "action": "account_history",
            "account": NANO_ADDRESS,
            "count": "5"
        })
        history = result.get("history", [])

        if not history:
            return

        latest = history[0]
        tx_hash = latest.get("hash", "")

        if last_tx_hash is None:
            last_tx_hash = tx_hash
            return

        if tx_hash != last_tx_hash:
            new_donations = []
            for tx in history:
                if tx.get("hash") == last_tx_hash:
                    break
                if tx.get("type") == "receive":
                    amount = int(tx.get("amount", 0)) / (10 ** 30)
                    new_donations.append(amount)

            for amount in reversed(new_donations):
                state["treasury_nano"] += amount
                timestamp = datetime.now().strftime("%H:%M:%S")
                state["last_donation"] = f"+{amount:.6f} Nano"
                state["donations"].insert(0, {"amount": amount, "time": timestamp})
                state["donations"] = state["donations"][:20]
                print(f"  ** NEW DONATION: +{amount:.6f} Nano! **")
                if amount >= 0.1:
                    dispense_seed()
                    water_wave()

            last_tx_hash = tx_hash
    except:
        pass

def get_growth_info():
    today = date.today()
    if today < PLANT_DATE:
        days_until = (PLANT_DATE - today).days
        return "Pre-Planting", f"Planting in {days_until} days", PLANT_DATE.strftime("%b %d")
    days_since = (today - PLANT_DATE).days
    elapsed = 0
    current_stage = GROWTH_STAGES[-1]["name"]
    for s in GROWTH_STAGES[:-1]:
        if days_since < elapsed + s["days"]:
            current_stage = s["name"]
            break
        elapsed += s["days"]
    harvest_date = PLANT_DATE + timedelta(days=TOTAL_GROW_DAYS)
    days_left = (harvest_date - today).days
    if days_left <= 0:
        progress = "Ready to harvest!"
    else:
        progress = f"{days_left} days to harvest"
    return current_stage, progress, harvest_date.strftime("%b %d")


def soak_cycle():
    """Soak-cycle watering: 3min on, 10min pause, repeat until 60% or 4 cycles."""
    global soak_in_progress, last_soak_complete
    soak_in_progress = True
    state["status"] = "SOAK CYCLE"
    state["watering"] = True
    total_gallons = 0

    try:
        for cycle in range(1, MAX_CYCLES + 1):
            pct = moisture_percent(chan.value)
            if pct >= MOISTURE_TARGET:
                print(f"  Soak cycle {cycle}: moisture {pct:.0f}% >= {MOISTURE_TARGET}%, done")
                break

            print(f"  Soak cycle {cycle}/{MAX_CYCLES}: watering {SOAK_ON}s...")
            state["status"] = f"SOAK {cycle}/{MAX_CYCLES}"
            GPIO.output(RELAY_PIN, GPIO.HIGH)
            gallons = count_flow(SOAK_ON)
            GPIO.output(RELAY_PIN, GPIO.LOW)
            total_gallons += gallons

            pct = moisture_percent(chan.value)
            print(f"  Soak cycle {cycle}: used {gallons:.4f} gal, moisture now {pct:.0f}%")

            if pct >= MOISTURE_TARGET or cycle == MAX_CYCLES:
                break

            print(f"  Soaking {SOAK_PAUSE}s...")
            state["status"] = f"SOAKING {cycle}/{MAX_CYCLES}"
            time.sleep(SOAK_PAUSE)

        cost = total_gallons * NANO_PER_GALLON
        # state["treasury_nano"] -= cost  # Removed: treasury now tracks total donations only
        timestamp = datetime.now().strftime("%b %d %H:%M:%S")
        state["watering_log"].insert(0, {
            "time": timestamp,
            "gallons": round(total_gallons, 4),
            "cost": round(cost, 6),
            "moisture": round(moisture_percent(chan.value), 1)
        })
        state["watering_log"] = state["watering_log"][:50]
        print(f">> Soak complete: {total_gallons:.4f} gal, cost {cost:.6f} Nano")
    except Exception as e:
        print(f"  Soak cycle error: {e}")
        GPIO.output(RELAY_PIN, GPIO.LOW)
    finally:
        state["watering"] = False
        state["status"] = "Watering Complete"
        soak_in_progress = False
        last_soak_complete = time.time()

def garden_loop():
    global last_weather_check
    print("=== AUTONOMOUS PUBLIC GARDEN ===")

    # Load real balance from blockchain
    state["treasury_nano"] = get_onchain_balance()
    print(f"  Treasury loaded: {state['treasury_nano']:.6f} Nano")
    print("  Auto-receive enabled (2s polling)\n")

    # Start auto-receive in its own thread
    receive_thread = threading.Thread(target=auto_receive_loop, daemon=True)
    receive_thread.start()

    while True:
        now = time.time()
        if now - last_weather_check > 600:
            state["rain_chance"] = check_weather()
            last_weather_check = now

        pct = moisture_percent(chan.value)
        state["moisture"] = round(pct, 1)
        rain = state["rain_chance"]
        treasury = state["treasury_nano"]
        gal_available = treasury / NANO_PER_GALLON

        if pct < MOISTURE_THRESHOLD and rain < RAIN_THRESHOLD:
            if soak_in_progress:
                pass  # soak cycle already running
            elif time.time() - last_soak_complete < COOLDOWN:
                mins_left = int((COOLDOWN - (time.time() - last_soak_complete)) / 60)
                state["status"] = f"Cooldown ({mins_left}m)"
            elif gal_available > 0:
                oled_display(f"Soil:{pct:.0f}% Rain:{rain}%", "SOAK CYCLE", f"Treasury:{treasury:.3f} N")
                threading.Thread(target=soak_cycle, daemon=True).start()
            else:
                state["status"] = "AWAITING FUNDING"
                oled_display(f"Soil:{pct:.0f}% Rain:{rain}%", "AWAITING FUNDING", "Treasury: 0 Nano")
        elif pct < MOISTURE_THRESHOLD and rain >= RAIN_THRESHOLD:
            state["status"] = "Rain Coming - Skipping"
            oled_display(f"Soil:{pct:.0f}% Rain:{rain}%", "RAIN COMING", f"Treasury:{treasury:.3f} N")
        else:
            state["status"] = "Healthy"
            oled_display(f"Soil:{pct:.0f}% Rain:{rain}%", "Status: OK", f"Treasury:{treasury:.3f} N")

        print(f"Soil: {pct:.0f}%  Rain: {rain}%  Treasury: {treasury:.4f}  Status: {state['status']}")
        time.sleep(5)

# --- Flask Dashboard ---
app = Flask(__name__)

DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
<title>Autonomous Public Garden</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    background: #0a0a0a;
    color: #e0e0e0;
    font-family: 'Courier New', monospace;
    padding: 30px;
  }
  h1 { color: #4ade80; font-size: 28px; margin-bottom: 5px; }
  .subtitle { color: #666; font-size: 14px; margin-bottom: 30px; }
  .grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    max-width: 900px;
  }
  .card {
    background: #1a1a1a;
    border: 1px solid #333;
    border-radius: 8px;
    padding: 20px;
  }
  .card-label {
    color: #888;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 1px;
  }
  .card-value {
    font-size: 36px;
    font-weight: bold;
    margin-top: 5px;
  }
  .card-sub { color: #666; font-size: 13px; margin-top: 5px; }
  .moisture { color: #60a5fa; }
  .rain { color: #a78bfa; }
  .treasury { color: #4ade80; }
  .water { color: #22d3ee; }
  .growth { color: #f9a825; }
  .status-card { grid-column: 1 / -1; text-align: center; }
  .status { font-size: 24px; }
  .status.healthy { color: #4ade80; }
  .status.watering { color: #22d3ee; }
  .status.awaiting { color: #f59e0b; }
  .status.rain { color: #a78bfa; }
  .full-width { grid-column: 1 / -1; }
  .donation-feed { max-height: 150px; overflow-y: auto; }
  .donation-item {
    padding: 6px 0;
    border-bottom: 1px solid #222;
    font-size: 14px;
  }
  .donation-amount { color: #4ade80; }
  .donation-time { color: #666; }
  .watering-item {
    padding: 6px 0;
    border-bottom: 1px solid #222;
    font-size: 13px;
    color: #888;
  }
  .watering-item span { color: #22d3ee; }
  .watering-log { max-height: 150px; overflow-y: auto; }
  .qr-section {
    grid-column: 1 / -1;
    text-align: center;
    padding: 20px;
  }
  .qr-section img {
    width: 160px;
    height: 160px;
    border-radius: 8px;
    margin: 10px 0;
  }
  .nano-address {
    font-size: 11px;
    color: #555;
    word-break: break-all;
    margin-top: 10px;
  }
  .donate-tiers {
    display: flex;
    justify-content: center;
    gap: 20px;
    margin-top: 10px;
    font-size: 13px;
    color: #666;
  }
  .donate-tiers span { color: #4ade80; }
  .donation-popup {
    display: none;
    position: fixed;
    top: 20px;
    left: 50%;
    transform: translateX(-50%);
    background: #14532d;
    border: 2px solid #4ade80;
    border-radius: 12px;
    padding: 20px 40px;
    font-size: 22px;
    color: #4ade80;
    z-index: 1000;
    text-align: center;
    animation: popIn 0.4s ease-out;
  }
  .donation-popup .amount {
    font-size: 32px;
    font-weight: bold;
    display: block;
    margin-top: 5px;
  }
  @keyframes popIn {
    0% { transform: translateX(-50%) scale(0.5); opacity: 0; }
    100% { transform: translateX(-50%) scale(1); opacity: 1; }
  }
  @keyframes fadeOut {
    0% { opacity: 1; }
    100% { opacity: 0; }
  }
  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
  }
  .watering-pulse { animation: pulse 1s infinite; }
</style>
</head>
<body>

<div class="donation-popup" id="donationPopup">
  Donation Received!
  <span class="amount" id="popupAmount"></span>
</div>

<h1>Autonomous Public Garden</h1>
<div class="subtitle">Publicly funded. Algorithmically irrigated. Transparently auditable.</div>

<div class="grid">
  <div class="card">
    <div class="card-label">Soil Moisture</div>
    <div class="card-value moisture" id="moisture">--%</div>
    <div class="card-sub">Threshold: 40%</div>
  </div>
  <div class="card">
    <div class="card-label">Rain Forecast (6hr)</div>
    <div class="card-value rain" id="rain">--%</div>
    <div class="card-sub">Skip watering if > 50%</div>
  </div>
  <div class="card">
    <div class="card-label">Garden Treasury</div>
    <div class="card-value treasury" id="treasury">-- Nano</div>
    <div class="card-sub" id="gallons">-- gallons available</div>
  </div>
  <div class="card">
    <div class="card-label">Water Applied</div>
    <div class="card-value water" id="water">-- gal</div>
    <div class="card-sub">Lifetime total</div>
  </div>
  <div class="card">
    <div class="card-label">Growth Stage</div>
    <div class="card-value growth" id="stage">--</div>
    <div class="card-sub" id="progress">--</div>
  </div>
  <div class="card">
    <div class="card-label">Estimated Harvest</div>
    <div class="card-value growth" id="harvest">--</div>
    <div class="card-sub" id="plantdate">--</div>
  </div>
  <div class="card status-card">
    <div class="card-label">System Status</div>
    <div class="card-value status" id="status">Loading...</div>
  </div>
  <div class="card donation-feed">
    <div class="card-label">Donation Feed</div>
    <div id="donations"></div>
  </div>
  <div class="card watering-log">
    <div class="card-label">Watering Log</div>
    <div id="waterlog"></div>
  </div>
  <div class="card qr-section">
    <div class="card-label">Fund This Garden</div>
    <img id="qrcode" src="" alt="QR Code">
    <div class="donate-tiers">
      <div><span>.001</span> Seed the Garden</div>
      <div><span>.01</span> Water Fund</div>
      <div><span>.1</span> Sponsor a Harvest</div>
    </div>
    <div class="nano-address" id="address"></div>
  </div>
</div>

<script>
let lastDonationCount = 0;

function showDonationPopup(amount) {
  const popup = document.getElementById('donationPopup');
  document.getElementById('popupAmount').textContent = '+' + amount.toFixed(6) + ' Nano';
  popup.style.display = 'block';
  popup.style.animation = 'popIn 0.4s ease-out';
  setTimeout(() => {
    popup.style.animation = 'fadeOut 0.6s ease-out forwards';
    setTimeout(() => { popup.style.display = 'none'; }, 600);
  }, 3000);
}

function update() {
  fetch('/api/state')
    .then(r => r.json())
    .then(d => {
      document.getElementById('moisture').textContent = d.moisture + '%';
      document.getElementById('rain').textContent = d.rain_chance + '%';
      document.getElementById('treasury').textContent = d.treasury_nano.toFixed(4) + ' Nano';
      document.getElementById('gallons').textContent = (d.treasury_nano / 0.1).toFixed(1) + ' gallons available';
      document.getElementById('water').textContent = d.total_gallons.toFixed(3) + ' gal';
      document.getElementById('address').textContent = d.address;
      document.getElementById('qrcode').src = 'data:image/png;base64,' + d.qr;
      document.getElementById('stage').textContent = d.growth_stage;
      document.getElementById('progress').textContent = d.growth_progress;
      document.getElementById('harvest').textContent = d.harvest_date;
      document.getElementById('plantdate').textContent = 'Planted: ' + d.plant_date;

      const statusEl = document.getElementById('status');
      statusEl.textContent = d.status;
      statusEl.className = 'card-value status';
      if (d.status === 'Healthy') statusEl.classList.add('healthy');
      else if (d.status === 'WATERING') statusEl.classList.add('watering', 'watering-pulse');
      else if (d.status.includes('AWAITING')) statusEl.classList.add('awaiting');
      else if (d.status.includes('Rain')) statusEl.classList.add('rain');

      if (d.donations.length > lastDonationCount && lastDonationCount > 0) {
        showDonationPopup(d.donations[0].amount);
      }
      lastDonationCount = d.donations.length;

      document.getElementById('donations').innerHTML = d.donations.map(x =>
        '<div class="donation-item">' +
        '<span class="donation-amount">+' + x.amount.toFixed(6) + ' Nano</span> ' +
        '<span class="donation-time">' + x.time + '</span></div>'
      ).join('');

      document.getElementById('waterlog').innerHTML = d.watering_log.map(x =>
        '<div class="watering-item">' +
        '<span>' + x.gallons + ' gal</span> | ' +
        x.moisture + '% moisture | ' +
        '<span>' + x.cost + ' Nano</span> | ' +
        x.time + '</div>'
      ).join('');
    });
}
setInterval(update, 2000);
update();
</script>
</body>
</html>
"""

@app.route('/')
def dashboard():
    return render_template_string(DASHBOARD_HTML)

@app.route('/api/state')
def api_state():
    stage, progress, harvest = get_growth_info()
    return jsonify({
        **state,
        "address": NANO_ADDRESS,
        "qr": QR_BASE64,
        "growth_stage": stage,
        "growth_progress": progress,
        "harvest_date": harvest,
        "plant_date": PLANT_DATE.strftime("%b %d, %Y")
    })

if __name__ == '__main__':
    garden_thread = threading.Thread(target=garden_loop, daemon=True)
    garden_thread.start()
    print("Dashboard: http://<your-pi-ip>:5000\n")
    app.run(host='0.0.0.0', port=5000)
