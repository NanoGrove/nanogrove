from rpi_ws281x import PixelStrip, Color
import time

LED_COUNT = 300
LED_PIN = 10
LED_FREQ_HZ = 800000
LED_DMA = 5
LED_BRIGHTNESS = 76
LED_INVERT = False
LED_CHANNEL = 0

strip = PixelStrip(LED_COUNT, LED_PIN, LED_FREQ_HZ, LED_DMA, LED_INVERT, LED_BRIGHTNESS, LED_CHANNEL)
strip.begin()
print("Strip initialized")

print("Setting red...")
for i in range(LED_COUNT):
    strip.setPixelColor(i, Color(255, 0, 0))
strip.show()
print("Done - should be red now")
time.sleep(3)

for i in range(LED_COUNT):
    strip.setPixelColor(i, Color(0, 0, 0))
strip.show()

