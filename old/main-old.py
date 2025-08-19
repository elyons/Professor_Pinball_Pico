from machine import Pin, I2C
import utime
from ssd1306 import SSD1306_I2C


# ---- Display Setup ----
# Using I2C0 on GPIO1 (SCL) and GPIO0 (SDA), as confirmed in your wiring
i2c = I2C(0, scl=1, sda=0, freq=400_000)
display = SSD1306_I2C(128, 64, i2c)

# ---- Matrix Setup ----
ROW_PINS = [2, 3]  # GPIO2, GPIO3 for rows
COL_PINS = [4, 5]  # GPIO4, GPIO5 for columns

row_inputs = [Pin(p, Pin.IN, Pin.PULL_DOWN) for p in ROW_PINS]
col_inputs = [Pin(p, Pin.IN, Pin.PULL_DOWN) for p in COL_PINS]

# ---- Debounce Settings ----
debounce_window = 5           # Number of samples to remember
activation_threshold = 3      # Must be active in at least this many samples

# Create a dictionary to store debounce counters
debounce_counts = {
    (r, c): [0] * debounce_window
    for r in range(len(row_inputs))
    for c in range(len(col_inputs))
}

# ---- Display Function ----
def update_display(active_lamps):
    display.fill(0)
    display.text("Active Lamps:", 0, 0)
    count=0
    for i, (r, c) in enumerate(active_lamps[:5]):  # Display up to 5 lamps
        display.text(f"R{r} C{c}", 0, 10 + i * 10)
        count = count+1
  
   
    if count == 0:
        display.fill(0)
        display.text("No active lamps detected",0,0)
    display.show()

# ---- Polling Loop ----
while True:
    # Step 1: Read matrix
    current_active = set()
    for r_idx, r in enumerate(row_inputs):
        if r.value():
            for c_idx, c in enumerate(col_inputs):
                if c.value():
                    current_active.add((r_idx, c_idx))

    # Step 2: Update debounce history
    for key in debounce_counts:
        history = debounce_counts[key]
        history.pop(0)
        history.append(1 if key in current_active else 0)

    # Step 3: Check debounced results
    active_lamps = []
    for key, history in debounce_counts.items():
        if sum(history) >= activation_threshold:
            active_lamps.append(key)

    # Step 4: Display
    update_display(active_lamps)

    # Step 5: Fast poll (below 2ms)
    utime.sleep_us(500)
