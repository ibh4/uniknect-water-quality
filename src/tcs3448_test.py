# TCS3448 14通道多光谱传感器 MicroPython 测试代码
# 接线: VCC->3V3(建议, 5V也可但需模块带稳压/电平转换), GND->GND,
#       SDA->D14(PB9), SCL->D15(PB8)
# I2C 地址: 0x59
from machine import I2C
import time

ADDR = 0x59

# 18 个数据寄存器对应的通道(与 AS7343 自动 SMUX 顺序一致)
CHANNELS = [
    'FZ  450nm', 'FY  555nm', 'FXL 600nm', 'NIR 855nm',
    'VIS_TL_0 ', 'VIS_BR_0 ', 'F2  425nm', 'F3  475nm',
    'F4  515nm', 'F6  640nm', 'VIS_TL_1 ', 'VIS_BR_1 ',
    'F1  405nm', 'F7  690nm', 'F8  745nm', 'F5  550nm',
    'VIS_TL_2 ', 'VIS_BR_2 ',
]

class TCS3448:
    def __init__(self, i2c, addr=ADDR):
        self.i2c = i2c
        self.addr = addr
        self._reset()
        self._init()

    def _w(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val]))

    def _r(self, reg, n=1):
        return self.i2c.readfrom_mem(self.addr, reg, n)

    def _reset(self):
        self._w(0xFA, 0x08)      # CONTROL: SW_RESET
        time.sleep_ms(200)

    def _init(self):
        self._w(0x80, 0x01)      # ENABLE: PON=1
        self._w(0xC6, 0x09)      # CFG1: AGAIN=256x
        self._w(0x81, 29)        # ATIME: 29
        self._w(0xD4, 599 & 0xFF)  # ASTEP 低字节
        self._w(0xD5, 599 >> 8)    # ASTEP 高字节
        self._w(0xD6, 0x60)      # CFG20: auto_smux=3 (18通道)
        self._w(0xCD, 0x00)      # LED 关闭
        time.sleep_ms(10)

    def read_id(self):
        self._w(0xBF, 0x10)      # CFG0: REG_BANK=1
        revid = self._r(0x59, 1)[0]
        partid = self._r(0x5A, 1)[0]
        self._w(0xBF, 0x00)      # 回到 bank0
        return revid, partid

    def read_raw(self):
        # 停止测量并清状态
        self._w(0x80, 0x01)
        st = self._r(0x93, 1)[0]
        self._w(0x93, st)
        self._r(0x94, 1)
        # 启动一次完整测量
        self._w(0x80, 0x03)      # PON + ALS_EN
        t0 = time.ticks_ms()
        while not (self._r(0x90, 1)[0] & 0x40):   # STATUS2.AVALID
            if time.ticks_diff(time.ticks_ms(), t0) > 3000:
                self._w(0x80, 0x01)
                raise OSError('TCS3448 timeout')
            time.sleep_ms(2)
        self._r(0x94, 1)                    # 锁存数据
        data = self._r(0x95, 36)            # ADATA0..17
        self._w(0x80, 0x01)                 # 停止
        return [data[i] | (data[i + 1] << 8) for i in range(0, 36, 2)]

    def read_all(self):
        raw = self.read_raw()
        return {CHANNELS[i].split()[0]: raw[i] for i in range(len(raw))}


i2c = I2C(1, freq=400000)
print('I2C devices:', [hex(a) for a in i2c.scan()])
sensor = TCS3448(i2c)
rev, part = sensor.read_id()
print('REVID=0x%02X  PARTID=0x%02X' % (rev, part))

values = sensor.read_raw()
print('%-10s %8s' % ('channel', 'count'))
for name, v in zip(CHANNELS, values):
    print('%-10s %8d' % (name, v))

spec = [v for name, v in zip(CHANNELS, values) if 'VIS' not in name]
print('14 spectral channels:', spec)
