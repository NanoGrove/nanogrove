import RPi.GPIO as GPIO
import time

GPIO.setmode(GPIO.BCM)
GPIO.setup(12, GPIO.OUT)

pwm = GPIO.PWM(12, 50)
pwm.start(0)

direction = True

def dispense():
    global direction
    if direction:
        pwm.ChangeDutyCycle(7.5)
    else:
        pwm.ChangeDutyCycle(2.5)
    time.sleep(0.5)
    pwm.ChangeDutyCycle(0)
    direction = not direction

try:
    print("Dispensing seed (forward)...")
    dispense()
    time.sleep(3)
    print("Dispensing seed (reverse)...")
    dispense()
    print("Done!")
finally:
    pwm.stop()
    GPIO.cleanup()
