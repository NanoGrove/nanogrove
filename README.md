# NanoGrove

An autonomous public garden powered by Nano cryptocurrency donations. Send Nano, the bird feeder dispenses seed and the garden bed waters itself.

Live at [nanogrove.org](https://nanogrove.org)

## How It Works

Donations of 0.1 Ӿ or more trigger:
- **Servo dispenser** drops seed into the bird feeder tray
- **Solenoid valve** opens to water the broccoli bed
- **LED strip** animates to celebrate the donation
- **Treasury** updates on the public dashboard

The system reads soil moisture and weather data, only watering when needed. Everything is logged on-chain — every drop, every seed, verifiable.

## Hardware

- Raspberry Pi 4 (4GB)
- Pi HQ Camera with 3.2mm CS-mount lens
- US Solid 3/4" brass solenoid valve (12V DC, NC)
- YF-S201 flow sensor
- ADS1115 ADC + capacitive soil moisture sensor
- WS2812B LED strip (300 LEDs)
- SG90 servo for seed dispensing
- SN74AHCT125N level shifter for LED data line
- Movo M1 USB lavalier microphone
- 5V/10A power supply (LEDs + cooling fan)

## Software Architecture

| File | Purpose |
|------|---------|
| `garden_dashboard.py` | Main app: Flask dashboard + Nano listener + hardware control |
| `generate_stats.py` | Pulls state from dashboard API, fetches weather, publishes JSON to GitHub Pages |
| `sync_stats.sh` | Cron wrapper that runs `generate_stats.py` every minute |
| `tests/` | Hardware test scripts for individual components |

## Setup

1. Install Python dependencies (see imports in `garden_dashboard.py`)
2. Place your Nano wallet seed in a file (default: `/home/jphuber/garden_seed.txt`)
3. Override the path with `NANOGROVE_SEED_FILE` env var if needed
4. Run `garden_dashboard.py` (recommended via systemd)

The bird feeder hopper level is tracked in `.dispenser_triggers.txt` — increments every dispense, reset to 0 when physically refilled.

## Stream Pipeline

The Pi outputs a 720p30 livestream to YouTube via `rpicam-vid` piped directly to `ffmpeg`. An overlay PNG (rendered hourly from HTML by Chromium headless) is composited on top. See related YouTube stream service for ffmpeg config.

## License

MIT — see LICENSE file. Fork it, fund it, plant beside it.
