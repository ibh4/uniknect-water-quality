# TCS3448 光谱曲线 - ST7735 实时显示(持续刷新版)
# 接线: SDA->D14(PB9)  SCL->D15(PB8)  VCC->3V3  GND->GND
# 屏幕: SPI1(SCK=PA5, MOSI=PA7), CS=PD14, DC=PF12
from machine import I2C, SPI
import time
import st7735

ADDR = 0x59
ATIME = 29
ASTEP = 99          # 599 -> 99, 单通道积分约 8.3ms
GAIN = 0x0A         # CFG1.AGAIN = 512x

SLOTS = [
    (0, 'FZ', 450), (1, 'FY', 555), (2, 'FXL', 600), (3, 'NIR', 855),
    (6, 'F2', 425), (7, 'F3', 475), (8, 'F4', 515), (9, 'F6', 640),
    (12, 'F1', 405), (13, 'F7', 690), (14, 'F8', 745), (15, 'F5', 550),
]
SLOTS.sort(key=lambda s: s[2])

X0, X1 = 12, 156
Y0, Y1 = 22, 84


class TCS3448:
    def __init__(self, i2c, addr=ADDR):
        self.i2c = i2c
        self.addr = addr
        self._w(0xFA, 0x08)
        time.sleep_ms(200)
        self._w(0x80, 0x01)
        self._w(0xC6, GAIN)
        self._w(0x81, ATIME)
        self._w(0xD4, ASTEP & 0xFF)
        self._w(0xD5, ASTEP >> 8)
        self._w(0xD6, 0x60)
        self._w(0xCD, 0x00)
        time.sleep_ms(10)

    def _w(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val]))

    def _r(self, reg, n=1):
        return self.i2c.readfrom_mem(self.addr, reg, n)

    def read_raw(self):
        self._w(0x80, 0x01)
        st = self._r(0x93, 1)[0]
        self._w(0x93, st)
        self._r(0x94, 1)
        self._w(0x80, 0x03)
        t0 = time.ticks_ms()
        while not (self._r(0x90, 1)[0] & 0x40):
            if time.ticks_diff(time.ticks_ms(), t0) > 1000:
                self._w(0x80, 0x01)
                raise OSError('timeout')
            time.sleep_ms(1)
        self._r(0x94, 1)
        data = self._r(0x95, 36)
        self._w(0x80, 0x01)
        return [data[i] | (data[i + 1] << 8) for i in range(0, 36, 2)]


i2c = I2C(1, freq=400000)
sensor = TCS3448(i2c)

spi = SPI(1, baudrate=10000000, polarity=0, phase=0)
lcd = st7735.LCD(spi, dc_pin='F12', cs_pin='D14')
lcd.set_rotation(3)

# ---- 静态布局(只画一次) ----
lcd.fill_screen(lcd.BLACK)
lcd.show_string(2, 0, 'TCS3448 Spectrum', lcd.WHITE, lcd.BLACK, 16)
lcd.draw_line(X0, Y0, X0, Y1, lcd.GRAY)
lcd.draw_line(X0, Y1, X1, Y1, lcd.GRAY)
lcd.show_string(4, Y1 + 3, '405', lcd.GRAY, lcd.BLACK, 16)
lcd.show_string(66, Y1 + 3, '600', lcd.GRAY, lcd.BLACK, 16)
lcd.show_string(128, Y1 + 3, '855', lcd.GRAY, lcd.BLACK, 16)

print('#READY ASTEP=%d' % ASTEP)

frames = 0
fps = 0
blink = 0
while True:
    t0 = time.ticks_ms()
    try:
        raw = sensor.read_raw()
    except Exception:
        lcd.fill_rectangle(0, Y1 + 20, 160, 22, lcd.BLACK)
        lcd.show_string(4, Y1 + 22, 'sensor error', lcd.RED, lcd.BLACK, 16)
        lcd.flush()
        time.sleep_ms(300)
        continue
    values = [raw[s[0]] for s in SLOTS]
    vmax = max(values) or 1

    # 清绘图区(保留坐标轴)
    lcd.fill_rectangle(X0 + 1, Y0, X1 - X0 - 1, Y1 - Y0, lcd.BLACK)

    n = len(values)
    pts = []
    for i in range(n):
        px = X0 + (X1 - X0) * i // (n - 1)
        py = Y1 - values[i] * (Y1 - Y0 - 2) // vmax
        if py < Y0 + 1:
            py = Y0 + 1
        pts.append((px, py))

    for i in range(n - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        steps = max(1, (x1 - x0) // 2)
        for k in range(steps + 1):
            lcd.draw_point(x0 + (x1 - x0) * k // steps,
                           y0 + (y1 - y0) * k // steps, lcd.GREEN)

    for px, py in pts:
        lcd.fill_rectangle(px - 1, py - 1, 2, 2, lcd.YELLOW)

    # 右上角闪烁块: 红/绿交替, 用来确认画面在实时刷新
    blink ^= 1
    lcd.fill_rectangle(150, 2, 8, 8, lcd.RED if blink else lcd.GREEN)

    # 底部状态(16 号字)
    lcd.fill_rectangle(0, Y1 + 20, 160, 22, lcd.BLACK)
    frame_ms = time.ticks_diff(time.ticks_ms(), t0)
    fps = 1000 // frame_ms if frame_ms else 0
    lcd.show_string(4, Y1 + 22, 'max %-5d %2d fps' % (vmax, fps),
                    lcd.CYAN, lcd.BLACK, 16)
    lcd.flush()

    frames += 1
    if frames % 5 == 0:
        print('#SPEC {"seq":%d,"v":[%s],"max":%d}' % (
            frames, ','.join(str(v) for v in values), vmax))
