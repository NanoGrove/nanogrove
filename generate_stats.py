import requests, json, re
from datetime import datetime, timezone

def time_ago(ts):
    try:
        dt = datetime.fromtimestamp(int(ts))
        diff = datetime.now() - dt
        secs = int(diff.total_seconds())
        if secs < 60: return f"{secs}s ago"
        if secs < 3600: return f"{secs//60}m ago"
        if secs < 86400: return f"{secs//3600}h ago"
        return f"{secs//86400}d ago"
    except:
        return "--"

def fetch_weather():
    try:
        r = requests.get(
            'https://api.open-meteo.com/v1/forecast',
            params={
                'latitude': 37.5407,
                'longitude': -77.4360,
                'current': 'temperature_2m,weather_code,precipitation',
                'temperature_unit': 'fahrenheit',
                'timezone': 'America/New_York'
            },
            timeout=8
        ).json()
        cur = r.get('current', {})
        code = cur.get('weather_code', 0)
        precip = cur.get('precipitation', 0) or 0
        cond_map = {
            0: 'Clear', 1: 'Mostly Clear', 2: 'Partly Cloudy', 3: 'Overcast',
            45: 'Fog', 48: 'Fog',
            51: 'Drizzle', 53: 'Drizzle', 55: 'Drizzle',
            61: 'Rain', 63: 'Rain', 65: 'Heavy Rain',
            71: 'Snow', 73: 'Snow', 75: 'Heavy Snow',
            80: 'Showers', 81: 'Showers', 82: 'Heavy Showers',
            95: 'Thunderstorm', 96: 'Thunderstorm', 99: 'Thunderstorm'
        }
        condition = cond_map.get(code, 'Unknown')
        if precip > 0.1 and code in [0, 1, 2, 3, 45, 48]:
            condition = 'Rain'
        return {
            'temp': round(cur.get('temperature_2m', 0)),
            'condition': condition,
            'rain_chance': 0,
            'precip_mm_hr': round(precip, 2)
        }
    except Exception:
        return {'temp': '--', 'condition': '', 'rain_chance': 0, 'precip_mm_hr': 0}

def get_hopper_level():
    try:
        with open('/home/jphuber/.dispenser_triggers.txt', 'r') as f:
            triggers = int(f.read().strip())
        level = max(0, 100 - (triggers * 5))
        return level
    except Exception:
        return 100

try:
    r = requests.get('http://127.0.0.1:5000/api/state', timeout=5)
    d = r.json()

    donations = d.get('donations', [])
    wlog = d.get('watering_log', [])
    big_donations = [x for x in donations if float(x.get('amount', 0)) >= 0.1]

    tx_count = 0
    recent_tx = []
    try:
        hist = requests.post('https://app.natrium.io/api', json={
            "action": "account_history",
            "account": d.get("address", ""),
            "count": "1000"
        }, timeout=10).json()
        receives = [x for x in hist.get('history', []) if x['type'] == 'receive']
        tx_count = len(receives)
        for i, tx in enumerate(receives[:10]):
            amt = int(tx.get('amount', '0')) / (10 ** 30)
            addr = tx.get('account', '')
            short = addr[:12] + '...' + addr[-6:] if len(addr) > 20 else addr
            recent_tx.append({
                "addr": short,
                "full_addr": addr,
                "amount": round(amt, 4),
                "garden_action": "Watered" if amt >= 0.1 else "Donated",
                "feeder_action": "Dispensed" if amt >= 0.1 else "--",
                "time_ago": time_ago(tx.get('local_timestamp', '0')),
                "active": i == 0,
                "hash": tx.get('hash', '')
            })
    except:
        tx_count = len(donations)

    plant_str = d.get("plant_date", "")
    days_sown = 0
    if plant_str:
        try:
            planted = datetime.strptime(plant_str, "%b %d, %Y")
            days_sown = (datetime.now() - planted).days
        except:
            pass

    progress_str = d.get("growth_progress", "")
    days_harvest = 0
    m = re.search(r'(\d+)', progress_str)
    if m:
        days_harvest = int(m.group(1))

    total_days = days_sown + days_harvest
    progress_pct = round((days_sown / total_days) * 100) if total_days > 0 else 0

    stats = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "treasury": {
            "total_donated": round(d.get("treasury_nano", 0), 4),
            "tx_count": tx_count
        },
        "garden": {
            "soil_moisture": round(d.get("moisture", 0)),
            "valve_status": "open" if d.get("watering", False) else "closed",
            "last_watered_ago": wlog[0].get("time", "--") if wlog else "--",
            "last_watered_volume": round(wlog[0].get("gallons", 0) * 3.785, 1) if wlog else 0,
            "flow_rate": 0,
            "total_water_liters": round(d.get("total_gallons", 0) * 3.785, 1)
        },
        "feeder": {
            "tray_level": get_hopper_level(),
            "last_dispensed_grams": 12,
            "last_dispensed_ago": donations[0].get("time", "--") if donations else "--",
            "servo_status": "idle",
            "today_seed_grams": len(big_donations) * 12,
            "today_dispense_cycles": len(big_donations)
        },
        "growing": {
            "emoji": "\U0001f966",
            "plant": "Broccoli",
            "days_since_sown": days_sown,
            "days_to_harvest": days_harvest,
            "progress_pct": progress_pct
        },
        "weather": fetch_weather(),
        "recent_tx": recent_tx
    }

    with open("/home/jphuber/nanogrove-data/stats.json", "w") as f:
        json.dump(stats, f, indent=2)
    print("stats.json updated")
except Exception as e:
    print(f"Error: {e}")
