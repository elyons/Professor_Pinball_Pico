from machine import Pin, I2C
import utime
import ssd1306

# ----- Matrix Config -----
NUM_COLS = 2
NUM_ROWS = 2

COL_PINS = [Pin(2, Pin.IN, Pin.PULL_DOWN), Pin(3, Pin.IN, Pin.PULL_DOWN)]
ROW_PINS = [Pin(4, Pin.IN, Pin.PULL_UP), Pin(5, Pin.IN, Pin.PULL_UP)]

# ----- OLED Setup -----
i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=400000)
oled = ssd1306.SSD1306_I2C(128, 64, i2c)

# ----- Matrix State Tracking -----
last_state = [[False for _ in range(NUM_ROWS)] for _ in range(NUM_COLS)]
confirmed_state = [[False for _ in range(NUM_ROWS)] for _ in range(NUM_COLS)]
last_change_time = [[0 for _ in range(NUM_ROWS)] for _ in range(NUM_COLS)]

ON_THRESHOLD_MS = 20
OFF_HOLD_TIME_MS = 150

# ----- Helpers -----
def poll_matrix(now):
    for col in range(NUM_COLS):
        if COL_PINS[col].value() == 1:
            for row in range(NUM_ROWS):
                row_active = ROW_PINS[row].value() == 0
                if row_active:
                    last_state[col][row] = True
                    last_change_time[col][row] = now
                else:
                    age = utime.ticks_diff(now, last_change_time[col][row])
                    if age > OFF_HOLD_TIME_MS:
                        last_state[col][row] = False

def update_confirmed(now):
    for c in range(NUM_COLS):
        for r in range(NUM_ROWS):
            if last_state[c][r]:
                confirmed_state[c][r] = True
            else:
                # Only clear if been off long enough
                age = utime.ticks_diff(now, last_change_time[c][r])
                if age > OFF_HOLD_TIME_MS:
                    confirmed_state[c][r] = False

def draw_oled(now):
    oled.fill(0)

    # Grid size and position
    square_size = 5
    spacing = 2
    offset_x = 0
    offset_y_raw = 0
    offset_y_conf = 32

    # Draw RAW state grid
    oled.text("RAW", 0, offset_y_raw)
    for r in range(NUM_ROWS):
        for c in range(NUM_COLS):
            if last_state[c][r]:
                x = offset_x + c * (square_size + spacing)
                y = offset_y_raw + 10 + r * (square_size + spacing)
                oled.fill_rect(x, y, square_size, square_size, 1)

    # Draw CONFIRMED state grid
    oled.text("CONF", 0, offset_y_conf)
    for r in range(NUM_ROWS):
        for c in range(NUM_COLS):
            if confirmed_state[c][r]:
                x = offset_x + c * (square_size + spacing)
                y = offset_y_conf + 10 + r * (square_size + spacing)
                oled.fill_rect(x, y, square_size, square_size, 1)

    oled.show()

def print_matrix():
    print("RAW:")
    for r in range(NUM_ROWS):
        print(" ".join("●" if last_state[c][r] else "." for c in range(NUM_COLS)))
    print("CONF:")
    for r in range(NUM_ROWS):
        print(" ".join("●" if confirmed_state[c][r] else "." for c in range(NUM_COLS)))
    print("-" * 16)

# ----- Main Loop -----
print("Polling-based lamp matrix reader started.")
next_report = utime.ticks_ms()
REPORT_INTERVAL_MS = 200

while True:
    now = utime.ticks_ms()
    poll_matrix(now)
    update_confirmed(now)

    if utime.ticks_diff(now, next_report) >= 0:
        print_matrix()
        next_report = utime.ticks_add(now, REPORT_INTERVAL_MS)

    draw_oled(now)
    utime.sleep_ms(5)
