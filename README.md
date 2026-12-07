# UniKnect 远程水质监测终端（TCS3448 + STM32F413 + EC200U 4G eSIM）

基于移远 UniKnect Gen1 Pro 开发套件的 4G 远程水质监测原型：TCS3448 十四通道多光谱传感器采集水的吸收光谱，STM32F413（MicroPython）完成空白校准、相对吸光度、浊度/COD 估算，EC200U 通过板载中国移动物联网 eSIM 与 MQTT 把数据送到云端，手机网页实时显示光谱曲线与污染指标。

![系统架构](docs/images/Mermaid_系统架构.png)

## 功能

- 12 通道光谱采集（405~855 nm），I2C 地址 0x59；
- 本地 1.8 英寸 TFT 实时光谱曲线（约 5 帧/秒）；
- 空白基线校准 + 相对吸光度；
- 浊度（745/855 nm）与 COD（405/425/450 nm + 浊度补偿）估算；
- 每秒输出一行 JSON，可通过 MQTT 上云；
- 手机竖屏网页：实时曲线、浊度/COD、空白校准、标定参数；
- 4G eSIM：免插卡，AT 验证注网/PDP/公网 ping 通过；
- 预留 GNSS 定位与远程控制命令。

## 硬件

| 部件 | 型号 | 说明 |
|---|---|---|
| 主控 | NUCLEO-F413ZH | STM32F413ZHT6，MicroPython |
| 4G 扩展板 | UniKnect Gen1 Pro（QADP-EC200UCNAA-Arduino-EVB） | EC200U-CN，eSIM + Nano SIM，GNSS |
| 光谱传感器 | ams OSRAM TCS3448 模块 | 14 通道，I2C 0x59 |
| 显示 | Arduino 1.8" TFT Shield | ST7735，SPI1 |
| 电源 | USB 5V | J401 / J403 |

## 接线

传感器接到最上层屏幕模块的扩展排针（与 NUCLEO 1:1 直通）：

| TCS3448 | 屏幕排针 | STM32 | 线色 |
|---|---|---|---|
| VCC | 3V3 | CN8-7 | 红 |
| GND | GND | CN8-11/13 | 黑 |
| SCL | SCL | PB8（D15 / CN7-2） | 绿 |
| SDA | SDA | PB9（D14 / CN7-4） | 蓝 |

![接线示意](docs/images/TCS3448_接线示意图.png)

注意：VCC 用 3.3V，不要接 5V；S502 拨到 MCU/ARDU 侧；模块一般自带 4.7kΩ 上拉。

## 快速开始

1. 用 STM32CubeProgrammer 烧录 UniKnect MicroPython 固件（NUCLEO-F413ZH，v1.6.0 Beta20260721）；
2. Thonny 选择 `MicroPython (generic)`，端口选 ST-Link 虚拟串口；
3. 把 `src/main.py` 上传为板端 `/flash/main.py`，复位运行；
4. 屏幕出现光谱曲线，串口每秒输出 `#SPEC {...}`；
5. PC 端运行 `src/pc_mqtt_bridge.py`（原型阶段串口→MQTT 桥接）；
6. 浏览器打开 `web/spectrum.html`（手机竖屏）查看实时曲线与浊度/COD。

## 数据格式

板端每秒输出一行：

```
#SPEC {"seq":4020,"v":[1161,1970,1943,1639,2989,2211,2999,2999,2998,2246,1145,1421],"max":2999}
```

`v[0..11]` 按波长排序：F1(405)、F2(425)、FZ(450)、F3(475)、F4(515)、F5(550)、FY(555)、FXL(600)、F6(640)、F7(690)、F8(745)、NIR(855)。

MQTT 主题：

```
uniknect/<IMEI>/spectrum    水质数据
uniknect/<IMEI>/status      在线状态/信号
uniknect/<IMEI>/cmd         控制命令
```

## 测量原理

空白基线 `B[i]`（空气或纯水），水样读数 `S[i]`：

```
A[i] = -log10(S[i] / B[i])
浊度(NTU) ≈ k_turb × (A[745] + A[855]) / 2
COD(mg/L) ≈ k_cod × (A[405] + A[425] + A[450]) / 3 − k_comp × 浊度
```

默认 `k_turb=1000`、`k_cod=120`、`k_comp=0.5`，可在手机网页“标定参数”中修改。

> TCS3448 没有 254 nm 紫外通道，COD 为可见光经验估算，不能替代国标方法；建议用标准液标定后用于趋势/预警。

## 实测结果

| 样品 | 浊度 | COD | 说明 |
|---|---|---|---|
| 空气（空白，无比色皿） | 0.0 NTU | — | 基线 |
| 自来水/清水 | 7.8 NTU | 0.0 mg/L | 曲线平缓 |
| 酱油原液 | 1263.3 NTU | 随参数 | 蓝紫吸收 + 近红外散射 |

![清水检测](docs/images/清水检测.jpg)
![酱油检测](docs/images/soy_sauce_2.jpg)

## 验证状态

- TCS3448 采集、12 通道、I2C 0x59：已实板验证；
- 本地 TFT 实时曲线：已实板验证；
- 空白/清水/酱油实测：已实拍验证；
- 4G eSIM 驻网、PDP、公网 ping：已通过 J401 AT 验证；
- MQTT + 手机网页：已端到端验证（原型阶段由 PC 串口桥接发布）；
- MCU↔EC200U 串口 AT：J308 已按 1-3/2-4 连接，仍有 AT 超时，待复测；
- GNSS 定位、远程控制：路径已确认，待实地联调。

## 目录结构

```
.
├── src/
│   ├── main.py              # 板端主程序（光谱采集 + TFT 曲线 + #SPEC 输出）
│   ├── tcs3448_test.py      # 传感器寄存器/通道自检
│   └── pc_mqtt_bridge.py    # PC 串口 → MQTT 桥接（原型）
├── web/
│   ├── spectrum.html        # 手机竖屏网页
│   └── mqtt.min.js
├── docs/
│   ├── PROJECT.md           # 完整项目介绍（造物计划投稿稿）
│   └── images/              # 实拍、接线图、Mermaid 架构图
├── LICENSE
└── README.md
```

## 参考

- TCS3448 数据手册：https://look.ams-osram.com/m/1c24b057e65ee61e/original/TCS3448-14-Channel-multi-spectral-sensor.pdf
- Quectel UniKnect Gen1 Pro 硬件指导 / 原理图 / 软件指导：https://github.com/quectel-develop/uniknect-micropython
- UniKnect Gen1 Pro 产品页：https://www.quectel.com.cn/product/uniknect-gen1-pro%E5%BC%80%E5%8F%91%E5%A5%97%E4%BB%B6

## License

MIT
