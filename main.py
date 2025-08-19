# Lamp matrix reader based of WPC Theatre of Magix
# Author: Eric Lyons (with help from ChatGPT 5)
#
# - Columns: GP2/GP3, active-LOW (PULL_UP, opto collector to GPIO, emitter to GND)
# - Rows:    GP4/GP5, active-LOW (PULL_UP)
# - Onboard aLED (WS2812 @ GPIO23): dim green when any lamp confirmed ON
# - OLED: RAW (left) + CONF (right) with labels
# - Pulse: newly confirmed cells blink for PULSE_MS
# - using this Pico: https://www.aliexpress.us/item/3256806677677249.html (has an WS2812B LED on board)
# - Demo using 2x2 matrix 

from machine import Pin, I2C
import utime
import ssd1306
import neopixel

# ----- Matrix Config -----
NUM_COLS = 2
NUM_ROWS = 2

# Columns: opto open-collector, pulled up, active-LOW
COL_PINS = [Pin(2, Pin.IN, Pin.PULL_UP), Pin(3, Pin.IN, Pin.PULL_UP)]
# Rows: opto open-collector, pulled up, active-LOW
ROW_PINS = [Pin(4, Pin.IN, Pin.PULL_UP), Pin(5, Pin.IN, Pin.PULL_UP)]

# ----- OLED Setup (I2C0 GP0/GP1 @ 0x3C) -----
i2c  = I2C(0, sda=Pin(0), scl=Pin(1), freq=400000)
oled = ssd1306.SSD1306_I2C(128, 64, i2c, addr=0x3C)

# ----- Onboard aLED (WS2812 on GPIO23) -----
LED_PIN = 23
np = neopixel.NeoPixel(Pin(LED_PIN, Pin.OUT), 1)

def led_set(r, g, b):
    np[0] = (r, g, b)
    np.write()

def led_green_dim():
    led_set(0, 40, 0)   # adjust brightness here (0–255)

def led_off():
    led_set(0, 0, 0)

# ----- Timing / Sampling -----
WIN_START  = 150      # us after column goes active
WIN_LEN    = 900      # us window
SAMPLES    = 5        # odd for majority
STEP_US    = WIN_LEN // SAMPLES

OFF_HOLD_TIME_MS        = 150
OFF_WINDOWS_FORCE_CLEAR = 3
REPORT_INTERVAL_MS      = 100   # ~10 Hz UI

# Pulse for newly confirmed cells
PULSE_MS   = 250

# ----- State -----
last_state        = [[False]*NUM_ROWS for _ in range(NUM_COLS)]
confirmed_state   = [[False]*NUM_ROWS for _ in range(NUM_COLS)]
last_change_time  = [[0]*NUM_ROWS     for _ in range(NUM_COLS)]
confirm_timestamp = [[0]*NUM_ROWS     for _ in range(NUM_COLS)]
off_count         = [[0]*NUM_ROWS     for _ in range(NUM_COLS)]
last_col_seen     = [0]*NUM_COLS

# ----- Splash -----
oled.fill(0)
oled.text("Lamp Reader", 0, 0)
oled.text("Init...", 0, 12)
oled.text("Cols:{}, Rows:{}".format(NUM_COLS, NUM_ROWS), 0, 24)
oled.show()
utime.sleep(1)
oled.fill(0); oled.show()

print("=" * 30)
print("Lamp Matrix Reader (active-LOW cols+rows + aLED)")
print(f"Cols: {NUM_COLS}, Rows: {NUM_ROWS}")
print("Starting up... waiting for signals.")
print("=" * 30)

# ----- Helpers -----
def detect_active_column_index():
    active = []
    for i, p in enumerate(COL_PINS):
        if p.value() == 0:  # column active when LOW
            active.append(i)
            if len(active) > 1:
                return None
    return active[0] if active else None

def sample_rows_majority():
    votes = [0]*NUM_ROWS
    for _ in range(SAMPLES):
        for r, p in enumerate(ROW_PINS):
            if p.value() == 0:  # row active when LOW
                votes[r] += 1
        if STEP_US > 0:
            utime.sleep_us(STEP_US)
    thresh = (SAMPLES // 2) + 1
    return [v >= thresh for v in votes]

def update_confirmed(now_ms):
    for c in range(NUM_COLS):
        for r in range(NUM_ROWS):
            if last_state[c][r]:
                if not confirmed_state[c][r]:
                    confirm_timestamp[c][r] = now_ms
                confirmed_state[c][r]  = True
                last_change_time[c][r] = now_ms
            else:
                age = utime.ticks_diff(now_ms, last_change_time[c][r])
                if age > OFF_HOLD_TIME_MS:
                    confirmed_state[c][r] = False

def any_confirmed():
    for c in range(NUM_COLS):
        for r in range(NUM_ROWS):
            if confirmed_state[c][r]:
                return True
    return False

def print_matrix():
    print("RAW:")
    for r in range(NUM_ROWS):
        print(" ".join("●" if last_state[c][r] else "." for c in range(NUM_COLS)))
    print("CONF:")
    for r in range(NUM_ROWS):
        print(" ".join("●" if confirmed_state[c][r] else "." for c in range(NUM_COLS)))
    print("-" * 16)

def draw_oled(now_ms):
    oled.fill(0)
    oled.text("C:", 0, 0)
    for i, p in enumerate(COL_PINS):
        oled.text(str(i) if p.value() == 0 else "-", 12 + 8*i, 0)
    oled.text("R:", 64, 0)
    for i, p in enumerate(ROW_PINS):
        oled.text(str(i) if p.value() == 0 else "-", 76 + 8*i, 0)

    left_x   = 0
    right_x  = 64
    top_y    = 10
    cell = 12
    gap  = 2

    def draw_block(x0, y0, title, show_confirm=False):
        oled.text(title, x0, y0)
        for c in range(NUM_COLS):
            cx = x0 + 18 + c*(cell+gap) + 1
            oled.text("C{}".format(c), cx, y0 + 8)
        for r in range(NUM_ROWS):
            ry = y0 + 18 + r*(cell+gap)
            oled.text("R{}".format(r), x0, ry+3)
            for c in range(NUM_COLS):
                x = x0 + 18 + c*(cell+gap)
                y = ry
                if show_confirm:
                    if confirmed_state[c][r]:
                        dt = utime.ticks_diff(now_ms, confirm_timestamp[c][r])
                        if 0 <= dt < PULSE_MS:
                            blink_on = ((now_ms // 100) & 1) == 0
                            if blink_on:
                                oled.fill_rect(x, y, cell, cell, 1)
                            else:
                                oled.rect(x, y, cell, cell, 1)
                        else:
                            oled.fill_rect(x, y, cell, cell, 1)
                    else:
                        oled.rect(x, y, cell, cell, 1)
                else:
                    if last_state[c][r]:
                        oled.fill_rect(x, y, cell, cell, 1)
                    else:
                        oled.rect(x, y, cell, cell, 1)

    draw_block(left_x,  top_y,  "RAW",  show_confirm=False)
    draw_block(right_x, top_y,  "CONF", show_confirm=True)
    oled.show()

# ----- Main loop -----
next_ui = utime.ticks_ms()

while True:
    now = utime.ticks_ms()
    col = detect_active_column_index()

    if col is None:
        # decay inactive cols/rows
        for c in range(NUM_COLS):
            age = utime.ticks_diff(now, last_col_seen[c])
            if age > OFF_HOLD_TIME_MS:
                for r in range(NUM_ROWS):
                    last_state[c][r] = False
                    confirmed_state[c][r] = False
        for c in range(NUM_COLS):
            for r in range(NUM_ROWS):
                age = utime.ticks_diff(now, last_change_time[c][r])
                if age > OFF_HOLD_TIME_MS:
                    last_state[c][r] = False
                    confirmed_state[c][r] = False
        if utime.ticks_diff(now, next_ui) >= 0:
            print_matrix()
            draw_oled(now)
            if any_confirmed():
                led_green_dim()
            else:
                led_off()
            next_ui = utime.ticks_add(now, REPORT_INTERVAL_MS)
        continue

    utime.sleep_us(WIN_START)
    rows_on = sample_rows_majority()

    last_col_seen[col] = now
    for r, on in enumerate(rows_on):
        if on:
            last_state[col][r]        = True
            last_change_time[col][r]  = now
            off_count[col][r]         = 0
        else:
            if off_count[col][r] < 255:
                off_count[col][r] += 1
            if off_count[col][r] >= OFF_WINDOWS_FORCE_CLEAR:
                last_state[col][r] = False
            else:
                age = utime.ticks_diff(now, last_change_time[col][r])
                if age > OFF_HOLD_TIME_MS:
                    last_state[col][r] = False

    update_confirmed(now)

    if utime.ticks_diff(now, next_ui) >= 0:
        print_matrix()
        draw_oled(now)
        if any_confirmed():
            led_green_dim()
        else:
            led_off()
        next_ui = utime.ticks_add(now, REPORT_INTERVAL_MS)
