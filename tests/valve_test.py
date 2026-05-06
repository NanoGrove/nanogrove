import RPi.GPIO as GPIO
import time

VALVE_PIN = 17

GPIO.setmode(GPIO.BCM)
GPIO.setup(VALVE_PIN, GPIO.OUT)
GPIO.output(VALVE_PIN, GPIO.LOW)  # Ensure valve starts closed

try:
    input("Press Enter to open the valve...")
    print("Opening valve...")
    GPIO.output(VALVE_PIN, GPIO.HIGH)

    for i in range(10, 0, -1):
        print(f"  Valve open — closing in {i}s...", end="\r")
        time.sleep(1)

    print("\nClosing valve...")
    GPIO.output(VALVE_PIN, GPIO.LOW)
    print("Valve closed. Test complete.")

finally:
    GPIO.output(VALVE_PIN, GPIO.LOW)
    GPIO.cleanup()
    print("GPIO cleaned up.")
