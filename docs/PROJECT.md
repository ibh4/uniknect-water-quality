# 「造物计划」- 一杯水里的光谱：基于 UniKnect Gen1 Pro 的 4G 远程水质监测终端

> 一台能“看见”水质的物联网原型：TCS3448 十四通道多光谱传感器采集水的吸收光谱，STM32F413 完成空白校准、吸光度换算与浊度/COD 估算，移远 EC200U 通过 4G eSIM 把数据送上云端，手机网页实时显示光谱曲线与污染指标；接上 GNSS 后还能知道污染发生在哪里。目标是把“采样—送检—等报告”变成“原位、连续、无人值守”的实时监测。

| 项目 | 内容 |
|---|---|
| 主控 | NUCLEO-F413ZH（STM32F413ZHT6，Cortex-M4，MicroPython） |
| 通信与感知底板 | 移远 UniKnect Gen1 Pro（QADP-EC200UCNAA-Arduino-EVB，EC200U-CN） |
| 传感器 | ams OSRAM TCS3448，14 通道多光谱，I2C 0x59 |
| 本地显示 | Arduino 1.8 英寸 TFT Shield（ST7735，160×128） |
| 云端/终端 | MQTT + 手机网页（竖屏实时曲线、浊度、COD） |
| 网络 | 板载中国移动物联网 eSIM，APN `cmiot` |
| 代码仓库 | https://github.com/ibh4/uniknect-water-quality |

---

## 一、故事背景或灵感思路介绍

我想解决的是一个很具体的场景：河道、养殖塘、饮用水源地或排污口，需要**长期、原位、连续**地知道水有没有变浑、有机物有没有升高。传统做法要么靠试剂（COD 重铬酸钾法、氨氮纳氏试剂法等），要么靠专用电极，普遍有三个问题：

1. **慢**：采样、加试剂、消解、比色，往往几十分钟到几小时；
2. **二次污染**：试剂本身有污染，废液需要处理；
3. **难以原位连续监测**：很难长期泡在水里每秒出数。

光学法提供了一条更轻的路：

- **浊度**：悬浮颗粒会散射/衰减光线，近红外波段（745/855 nm）对颗粒最敏感，受水色影响小；
- **COD**：溶解性有机物在紫外—蓝紫波段有吸收，可用 405~475 nm 的吸光度做经验估算；
- **多光谱**：不是只测一个点，而是同时测 12 个波长，得到一条“水的吸收指纹”，比单波长更抗干扰，也能区分“浑浊”与“有机污染”。

为什么必须是 4G？水质监测点通常在户外、河边、井下，Wi-Fi 离开路由器就失联；只有蜂窝网络才能让设备“扔到现场就能回传”。本项目使用 UniKnect Gen1 Pro 板载的**中国移动物联网 eSIM**，不需要插卡、不需要现场配网，上电驻网后即可通过 MQTT 把数据送到云端，手机在任何有网络的地方都能查看。

一句话定义：**这是一台给水环境用的“光谱眼睛 + 4G 嘴巴”**——TCS3448 负责看见水的颜色和浑浊，STM32 负责把光谱换算成浊度/COD，EC200U 负责把结果送上云，手机网页负责让人一眼看懂。

项目边界也要说清楚：TCS3448 只有 405~855 nm 的可见光/近红外通道，没有 254 nm 紫外通道，所以 COD 是用可见光波段做的**经验估算**，用于趋势判断和超标预警，不能替代国标实验室方法；后续可以通过增加 UV 通道和标准液标定提高精度。

---

## 二、所使用到的硬件介绍

### 2.1 三层板卡构成

| 层 | 板卡/模组 | 型号 | 本项目职责 |
|---|---|---|---|
| 通信与感知底板 | 移远 UniKnect Gen1 Pro 扩展板 | QADP-EC200UCNAA-Arduino-EVB，EC200U-CN | 4G Cat.1、eSIM、GNSS、电源、Arduino 接口 |
| 主控与处理 | NUCLEO-F413ZH | STM32F413ZHT6，Cortex-M4 100MHz，1.5MB Flash，320KB RAM | 光谱采集、空白校准、吸光度/浊度/COD 计算、屏幕刷新、串口输出 |
| 本地显示 | Arduino 1.8 英寸 TFT Shield | ST7735，160×128，SPI | 实时光谱曲线、最大值、帧率 |
| 光谱传感 | TCS3448 模块 | 14 通道多光谱，380~1000nm，I2C 0x59 | 采集 12 个波长的原始计数 |

![官方系统架构](images/官方_系统架构.png)

> 图 1 官方系统架构：传感器 → 主控 → 移远模组 → 云端 → 终端。图源：Quectel UniKnect Gen1 Pro 硬件指导。

### 2.2 板上器件与接口

![官方扩展板标注](images/官方_扩展板.png)

> 图 2 扩展板关键接口标注。图源：Quectel UniKnect Gen1 Pro 硬件指导。

| 器件/接口 | 丝印或地址 | 用途 | 状态/备注 |
|---|---|---|---|
| EC200U LTE Cat.1 | U101 | 蜂窝通信、GNSS、AT/MQTT | 已使用 |
| eSIM | 板载贴片卡 | 中国移动物联网，ICCID `898604911026C0110614` | 已激活、已注网 |
| Nano SIM | USIM1 + S501 | 外部卡，S501 切 ESIM/USIM | 默认 ESIM |
| 模组 USB | J401 Type-C | AT 命令、抓 log、升级 | 已使用（COM9） |
| 调试双串口 | J403 + CP2105 | Enhanced 看 DEBUG，Standard 监测 MCU↔模组 | 已使用 |
| 串口选择 | J308 | NUCLEO-144 用 1-3、2-4 两个跳线帽 | 已按图连接 |
| I2C 选择 | S502 | 板载传感器 I2C 接 MCU 或模组 | 拨到 MCU/ARDU |
| GNSS 天线 | J102 | 无源 GPS/北斗天线 | 已预留 |
| Arduino 接口 | J301~J304 | 与 NUCLEO 垂直堆叠 | 已使用 |

### 2.3 外接件与供电

外接件包括：TCS3448 光谱模块、石英比色皿、1.8 英寸 TFT 盾板、LTE 天线、GNSS 天线、USB 数据线、5V 电源。官方手册给出 DC 输入 4.5~5.5V、典型 5V；实际使用 USB 5V 供电即可。

![设备与手机](images/设备与手机.jpg)

> 图 3 整机与手机：底层 NUCLEO-F413ZH + UniKnect 扩展板，顶层 1.8 英寸 TFT，侧边接 TCS3448 模块。

![设备特写](images/设备特写.jpg)

> 图 4 设备特写：屏幕显示实时光谱曲线，右侧为扩展板 Arduino 排针与接线。

---

## 三、方案框图和项目设计思路介绍

### 3.1 系统架构与数据流

![Mermaid 系统架构](images/Mermaid_系统架构.png)

> 图 5 系统架构（Mermaid 绘制）：TCS3448 → I2C → STM32F413 → UART/AT → EC200U（4G + eSIM）→ LTE → MQTT → 手机网页；GNSS 提供位置，网页可下发控制命令。

板上链路：

- **采集**：TCS3448 通过 I2C1（PB8/PB9）输出 12 个波长的 16 位计数；
- **处理**：STM32 做空白基线、相对吸光度、浊度/COD 估算，并驱动 TFT 实时画曲线；
- **上云**：EC200U 通过 4G eSIM 驻网，MQTT 发布 JSON 数据；
- **展示**：手机网页订阅 MQTT，显示曲线、浊度、COD，并可下发“采集空白/改周期/改增益”等命令。

### 3.2 TCS3448 传感器结构与引脚

![TCS3448 模块实物](images/TCS3448_模块实物.png)

> 图 6 本项目使用的 TCS3448 蓝色模块，引出 4 个引脚：GND、VCC、SCL、SDA；VCC 接 3.3V，I2C 地址 0x59。

![TCS3448 功能框图](images/传感器框图_裁剪.png)

> 图 7 TCS3448 功能框图。图源：ams OSRAM TCS3448 数据手册，PDF：https://look.ams-osram.com/m/1c24b057e65ee61e/original/TCS3448-14-Channel-multi-spectral-sensor.pdf

内部结构可以理解为：

- **光电二极管阵列** + 直接镀在硅片上的**干涉滤光片**，每个通道对应一个窄带波长；
- **内置光圈**控制进光，减少杂散光；
- **ADC** 把光电流转成 16 位计数；
- **I2C 从机（0x59）** 负责寄存器访问；
- 还带 **LED 驱动** 和 **GPIO/INT**，可做光源同步、触发采集。

![TCS3448 引脚](images/传感器引脚_裁剪.png)

> 图 8 TCS3448 引脚定义。图源：ams OSRAM TCS3448 数据手册。

本项目实际使用 12 个通道：

| 通道 | 波长 | 通道 | 波长 |
|---|---|---|---|
| F1 | 405 nm | F2 | 425 nm |
| FZ | 450 nm | F3 | 475 nm |
| F4 | 515 nm | F5 | 550 nm |
| FY | 555 nm | FXL | 600 nm |
| F6 | 640 nm | F7 | 690 nm |
| F8 | 745 nm | NIR | 855 nm |

![传感器阵列标注图](images/传感器阵列_标注.png)

> 图 9 传感器阵列标注：NIR/F8 用于浊度，F1/F2/FZ 用于 COD，C 提供参考，FD 做全光谱/闪烁检测；右侧为“空白 → 水样 → 吸光度 → 浊度/COD”的计算逻辑。

### 3.3 传感器接线：接到屏幕扩展排针

实际接线时，传感器不是直接插到 NUCLEO，而是接到**最上层屏幕模块的扩展排针**：SDA/SCL 取自右侧数字排针末端的 SDA、SCL，3V3/GND 取自左侧电源排针。屏幕排针与 NUCLEO 1:1 直通。

![TCS3448 接线示意图](images/TCS3448_接线示意图.png)

> 图 10 传感器接线示意：VCC→3V3（红）、GND→GND（黑）、SCL→PB8/D15（绿）、SDA→PB9/D14（蓝），并画出 4.7kΩ 上拉。

| TCS3448 模块 | 屏幕扩展排针 | STM32 引脚 | 建议线色 |
|---|---|---|---|
| VCC | 3V3 | CN8-7（+3.3V） | 红 |
| GND | GND | CN8-11/13（GND） | 黑 |
| SCL | SCL | PB8（Arduino D15 / CN7-2） | 绿 |
| SDA | SDA | PB9（Arduino D14 / CN7-4） | 蓝 |

![传感器接线特写](images/TCS3448_接线特写.jpg)

> 图 11 传感器 4 针接线特写：GND、VCC、SCL、SDA 对应插入杜邦线。

![整机接线实拍](images/整机接线实拍.jpg)

> 图 12 整机接线实拍：传感器线从顶层屏幕排针引出，屏幕实时显示光谱曲线。

注意事项：

1. **VCC 接 3V3，不要接 5V**：模块虽然可能带稳压，但 I2C 上拉若接到 5V，会把 5V 电平灌到 STM32 的 PB8/PB9；
2. 屏幕排针丝印是 **SDA、SCL、AREF、GND**，传感器接对应的 SDA / SCL / 3V3 / GND；
3. 模块一般自带 4.7kΩ 上拉；若用裸芯片或长线，SDA/SCL 各加一个 4.7kΩ 到 3V3；
4. 接线前先断电，**S502 拨到 MCU/ARDU 侧**；
5. 传感器地址 **0x59**，与板载 0x19、0x38 不冲突，共用 `I2C(1)`。

### 3.4 关键设计取舍

- **用 3.3V 而不是 5V**：TCS3448 裸片 I2C 是 1.8V，模块带电平转换；但为了不给 STM32 的 PB8/PB9 灌 5V，统一用 3.3V 供电；
- **空白基线而不是绝对光强**：每次测水前先记录空气/纯水基线 `B[i]`，用相对吸光度消除光源老化、环境光、传感器个体差异；
- **可见光 COD 只做趋势**：没有 254 nm 紫外通道，COD 用 405/425/450 nm 吸光度并扣浊度补偿，定位为“超标预警/趋势监测”，不做仲裁；
- **本地显示 + 云端并行**：TFT 约 5 帧/秒实时曲线，MQTT 降频到 1 Hz 上传，既保证现场可看，又省流量；
- **传感器共用 I2C1**：板载 0x19（加速度）、0x38（温湿度）与 0x59（光谱）挂同一条总线，接线简单，扫描即可确认。

### 3.5 外观结构件

本项目目前为**裸板堆叠验证**（见图 3、图 4、图 12），未制作定制外壳。结构方案是：底层 NUCLEO + UniKnect 扩展板，顶层 TFT 盾板，TCS3448 通过 4 根杜邦线接到屏幕排针；后续计划做 3D 打印支架，把传感器、比色皿槽和天线固定到便于现场放置的位置，并做一版防水探头。

---

## 四、调试软件介绍、软件流程图及关键代码介绍

### 4.1 工具链与环境

| 项目 | 工具/版本 | 用途 |
|---|---|---|
| 主控开发 | Thonny 4.1.7 | MicroPython 源码编辑、REPL、文件上传 |
| 固件烧录 | STM32CubeProgrammer 2.18.0 + ST-LINK 驱动 | 烧录 UniKnect MicroPython 固件（v1.6.0，NUCLEO-F413ZH） |
| 移远 USB 驱动 | Quectel Windows USB Driver V1.0.19 | J401 枚举 AT/Diag/Modem/NMEA/ECM 口 |
| 调试串口 | CP210x 驱动 + J403 | Enhanced/Standard 双串口，监测 MCU↔模组 |
| 网络调试 | AT 命令（J401，COM9） | 查 eSIM、信号、注网、PDP、ping |
| 云端 | MQTT Broker（测试用 `broker.emqx.io`） | 设备发布、手机网页订阅 |
| 手机端 | 自建竖屏网页（HTML + MQTT over WebSocket） | 实时曲线、浊度/COD、空白校准 |

环境搭建步骤：

1. 安装 Thonny、STM32CubeProgrammer、Quectel USB 驱动、CP210x 驱动；
2. 用 STM32CubeProgrammer 烧录 `UniKnect_MicroPython_F413ZH_v1.6.0_Beta20260721.elf`；
3. Thonny 选择 `MicroPython (generic)`，端口选 ST-Link 虚拟串口（COM4）；
4. 接 J401 到电脑，用 AT 命令确认 eSIM/网络；
5. 上电后运行 `/flash/main.py`，屏幕出现实时光谱曲线。

### 4.2 软件流程

![Mermaid 通讯流程](images/Mermaid_通讯流程.png)

> 图 13 通讯流程（Mermaid）：上电 → AT 握手/eSIM 识别 → PDP 激活 → MQTT 连接 → 每秒发布 → 手机订阅 → 下发控制命令 → MCU 执行。

![Mermaid 算法逻辑](images/Mermaid_算法逻辑.png)

> 图 14 算法逻辑（Mermaid）：空白采集 → 水样采集 → 相对吸光度 → 浊度/COD → 屏幕显示/上云。

软件流程说明：

1. 上电后初始化 I2C1、SPI1/ST7735、按键与屏幕；
2. 读取 TCS3448 的 PARTID/REVID，确认 0x59 在线；
3. 进入主循环：配置 SMUX → 启动测量 → 等待 AVALID → 批量读 18 个寄存器（36 字节）；
4. 把 12 个光谱通道按波长排序，计算最大值并自动缩放画曲线；
5. 若有空白基线，计算吸光度、浊度、COD；没有基线则只显示原始计数；
6. 每 5 帧（约 1 秒）把 JSON 通过串口/MQTT 发出；
7. 手机网页订阅主题，实时刷新曲线与大数字。

### 4.3 关键代码

**（1）I2C 扫描：先确认传感器在线**

```python
from machine import I2C
i2c = I2C(1)                      # SCL=PB8, SDA=PB9
print([hex(a) for a in i2c.scan()])
# ['0x19', '0x38', '0x59']      # 加速度、温湿度、TCS3448
```

**（2）TCS3448 采集：SMUX + AVALID + 批量读**

```python
class TCS3448:
    def __init__(self, i2c, addr=0x59):
        self.i2c = i2c
        self.addr = addr
        self.reset()
        self.enable()
        self.set_gain(0x0A)       # 512x
        self.set_atime(29)        # 32 步
        self.set_astep(99)        # 8.3ms/通道

    def read_channels(self):
        self.write(0x00, 0x30)    # 自动 SMUX
        self.write(0x80, 0x01)    # 启动
        while not (self.read(0x93) & 0x80):
            pass
        raw = self.read_block(0x94, 36)
        # 18 个 16 位寄存器，按数据手册顺序解析
        ...
```

**（3）吸光度 / 浊度 / COD**

```python
import math

def absorbance(s, b):
    return -math.log10(max(s, 1) / max(b, 1))

A = [absorbance(S[i], B[i]) for i in range(12)]

turbidity = K_TURB * (A[10] + A[11]) / 2          # F8 745nm, NIR 855nm
cod = K_COD * (A[0] + A[1] + A[2]) / 3 - K_COMP * turbidity
# 默认 K_TURB=1000, K_COD=120, K_COMP=0.5
```

**（4）MQTT 组包与发布**

```python
import json
from umqtt.simple import MQTTClient

payload = json.dumps({
    "dev": "866224089598048",
    "seq": seq,
    "v": [int(x) for x in S],
    "max": max(S),
})
client.publish("uniknect/866224089598048/spectrum", payload)
```

**（5）上电 AT 初始化（EC200U）**

```
AT              → OK            握手
ATI             → EC200U-CN     模组型号/固件
AT+CPIN?        → +CPIN: READY  eSIM 识别正常
AT+QCCID        → 898604...     物联网卡 ICCID
AT+CSQ          → +CSQ: 12,99   信号强度
AT+CREG?        → 0,1           已注册网络
AT+CGATT?       → 1             已附着 LTE
AT+QNWINFO      → TDD LTE B39   网络制式/频段
AT+COPS?        → CHINA MOBILE  运营商

AT+QICSGP=1,1,"cmiot","","",1   设置 APN
AT+QIACT=1                      激活 PDP
AT+QIACT?                       → 10.230.x.x 内网 IP
AT+QPING=1,"www.baidu.com"      → 4/4 通
```

![J308 引脚顺序](images/J308引脚顺序.png)

> 图 15 J308 引脚顺序：NUCLEO-144 使用 1-3、2-4 两个跳线帽。

### 4.4 验证状态声明

| 项目 | 状态 |
|---|---|
| TCS3448 采集、12 通道光谱、I2C 0x59 | 已实板验证，`scan()` 可见 0x59，读数正常 |
| 本地 TFT 实时曲线（约 5 帧/秒） | 已实板验证，屏幕持续刷新 |
| 空白 / 清水 / 酱油实测 | 已实拍验证：0 / 7.8 / 1263.3 NTU |
| EC200U 4G eSIM 驻网、PDP、公网 ping | 已通过 J401 AT 验证（CPIN READY、IP 10.230.x.x、ping 4/4） |
| MQTT 上云 + 手机网页 | 已端到端验证（原型阶段由 PC 串口桥接发布） |
| MCU↔EC200U 串口 AT | J308 已按 1-3/2-4 连接，原型阶段仍有 AT 超时，待复测；当前用 USB/PC 桥接跑通全链路 |
| GPS/GNSS 定位 | 硬件与 AT 路径已确认，定位数据待实地复测 |
| 远程控制命令 | 协议已设计（`set_interval`/`set_gain`/`capture_blank`），待联调 |
| COD 精度 | 可见光经验估算，未做标准液标定；定位为趋势/预警 |

---

## 五、功能展示图及说明

### 5.1 本地屏幕实时曲线

![清水测量实拍](images/清水测量.jpg)

> 图 16 本地 TFT 实拍：横轴 405→855 nm 共 12 个通道，绿色曲线、黄色通道点，左上角显示最大值和帧率（约 5 fps）。

本地屏幕每帧约 200ms，测量约 31ms，绘制约 170ms；曲线按当前最大值自动归一化，环境变亮/变暗不需要手动调。

### 5.2 空白、清水、酱油的实测区别

![空白测量](images/空白_无比色皿.jpg)

> 图 17 空白：不放石英比色皿，传感器直接对空气，记录 12 通道基线 `B[i]`，浊度显示 0.0 NTU。

![清水检测](images/清水检测.jpg)

> 图 18 清水：石英比色皿装自来水，手机端浊度 **7.8 NTU**、COD **0.0 mg/L**，光谱曲线平缓。

![酱油检测 1](images/soy_sauce_1.jpg)

> 图 19 酱油检测（一）：酱油原液与比色皿实拍。

![酱油检测 2](images/soy_sauce_2.jpg)

> 图 20 酱油检测（二）：手机端浊度 **1263.3 NTU**，蓝紫波段吸收显著增强。

| 样品 | 浊度（估算） | COD（估算） | 光谱表现 | 说明 |
|---|---|---|---|---|
| 空气（空白，无石英比色皿） | **0.0 NTU** | — | 曲线平坦，作为基线 | 空白校准 |
| 自来水/清水 | **7.8 NTU** | **0.0 mg/L** | 整体吸收很低、曲线平缓 | 清水基准 |
| 酱油原液 | **1263.3 NTU** | 随参数变化 | 蓝紫 405~475nm 吸收明显增强，近红外散射升高 | 高色度 + 高颗粒 |
| 某水样示例 | 0.0 NTU | **108.0 mg/L** | 见手机截图 | 演示 COD 输出 |

原因很直观：

- **清水**：几乎不吸收可见光，各通道吸光度接近 0；
- **酱油**：深色液体强烈吸收蓝紫光 → 蓝紫波段吸光度升高；同时含颗粒/胶体 → 近红外散射增强，浊度大幅上升；两者叠加使 COD 估算值明显变大。

### 5.3 手机网页

![手机网页截图](images/手机网页截图.jpg)

> 图 21 手机竖屏网页：顶部 MQTT 连接状态，大数字显示浊度 NTU / COD mg/L，中间实时吸收光谱曲线，下方 12 通道数值与“采集空白/标定参数”按钮。

功能：

- 顶部状态：绿色 = MQTT 已连接；
- 大数字：**浊度 NTU**、**COD mg/L**；
- **“采集空白（无水中）”**：一键保存空气/纯水基线；
- 实时吸收光谱曲线（405~855 nm）；
- 12 个通道的原始计数 + 吸光度；
- “标定参数”：`k_turb / k_cod / k_comp` 可调，存在手机本地。

技术上用 **MQTT over WebSocket** 订阅云端主题，手机连 Wi-Fi 或 4G 都能看，不需要装 App。

### 5.4 浊度与 COD 的计算方式

**（1）空白基线**：先让传感器不放水（空气）或放纯水，记录 12 个通道的基线 `B[i]`，相当于分光光度计的“空白比色皿”，消除光源亮度、环境光、传感器个体差异。

**（2）相对吸光度**：水样读数 `S[i]`，按 Beer-Lambert 定律：

```
A[i] = -log10( S[i] / B[i] )
```

`S/B = 1` → 吸光度 0；`S/B` 越小 → 吸光度越大 → 该波长被吸收/散射得越多。

**（3）浊度**：选近红外 745 nm（F8）和 855 nm（NIR）：

```
Turbidity(NTU) ≈ k_turb × ( A[745] + A[855] ) / 2
```

默认 `k_turb = 1000`。近红外对悬浮颗粒散射敏感、对水色不敏感。

**（4）COD**：选蓝紫 405/425/450 nm（F1/F2/FZ），并扣除浊度带来的颗粒散射：

```
COD(mg/L) ≈ k_cod × ( A[405] + A[425] + A[450] ) / 3
             − k_comp × Turbidity
```

默认 `k_cod = 120`、`k_comp = 0.5`。三个系数都可以在手机网页的“标定参数”里修改，并用已知浓度的标准液重新标定。

> 注意：TCS3448 没有 254 nm 紫外通道，COD 是用可见光波段做的**经验估算**，不能替代国标方法；如果要更准，需要增加 254 nm UV 通道或专用 UV LED + 探测器。

---

## 六、项目中遇到的难题及解决方法

### 6.1 Quectel USB 驱动被 Windows“内存完整性”拦截

**现象**：J401 插上后设备管理器出现黄色感叹号，Quectel AT 口无法使用，错误码 Code 39。

**排查**：查看设备状态发现驱动签名/过滤驱动被 HVCI（内存完整性）拦截；对照 `oem*.inf`，定位到旧的 Quectel 过滤驱动。

**根因**：Windows 11 默认开启内存完整性，旧版过滤驱动不兼容。

**修法**：删除不兼容的 `oem100.inf`，改用 Windows 通用 USB 复合驱动；重新插拔后 AT/Diag/Modem/NMEA/ECM 全部枚举，AT 口为 COM9。

**验证**：`AT`、`ATI` 均正常返回，后续 eSIM/注网/PDP 查询全部通过。

### 6.2 MCU↔EC200U 串口 AT 超时

**现象**：固件启动日志每 5 秒打印 `AT timeout`，模组不回应；但 J401 直接用 USB 发 AT 一切正常。

**排查**：对照原理图与官方图 15，确认 J308 应为 1-3、2-4 两个跳线帽；检查 S502（I2C 选择）与 S501（SIM 选择）均不影响 UART；用 CP2105 Standard 口监测 MCU 发出的 AT。

**根因**：原型阶段 J308/电平链路仍有问题，MCU 的 USART6 与 EC200U 主串口未完全打通（待复测）。

**修法**：先用 PC 串口桥接把“光谱采集 → MQTT → 手机网页”全链路跑通；同时保留 J308 正确接法，下一步复测 MCU 端 `quectel.Network` + `umqtt.simple` 的直连发布。

**验证**：PC 桥接下手机网页 1 秒级刷新正常；4G eSIM 的驻网/PDP/ping 已独立验证。

### 6.3 eSIM 默认选择与 APN

**现象**：不确定是否必须插 Nano SIM；`AT+CPIN?` 一开始超时。

**排查**：查阅硬件指导，确认板载贴片 eSIM 与 Nano SIM 通过 S501 切换，默认 ESIM；模组开机后需确认 `AT+CPIN?`。

**根因**：模组未上电/未注网时 `CPIN` 会超时；eSIM 需要正确的 APN 才能激活 PDP。

**修法**：S501 保持在 ESIM；`AT+QICSGP=1,1,"cmiot","","",1` 设置中国移动物联网 APN，`AT+QIACT=1` 激活 PDP。

**验证**：`AT+CPIN?` 返回 READY，ICCID `898604911026C0110614`；`AT+QIACT?` 返回 `10.230.70.117`；`AT+QPING` 4/4 通。

### 6.4 屏幕中文/小字体乱码

**现象**：早期在 160×128 屏幕上用 8 号字显示中文，出现方块/乱码，底部信息看不清。

**排查**：ST7735 驱动只带 ASCII 字库，中文需要额外点阵字库；8 号字在 160×128 上也太小。

**修法**：界面改为纯 ASCII + 16 号字，底部只显示 `405/600/855` 和 `max/fps`；中文全部放到手机网页端。

**验证**：本地屏幕文字清晰，手机网页中文正常。

### 6.5 光谱通道饱和

**现象**：强光下 F5/FY/FXL/F6 等通道读到 2999（ADC 满量程），曲线削顶。

**排查**：GAIN=512x、ASTEP=99 时积分时间偏长；环境光过强导致饱和。

**修法**：手机网页顶部做饱和提示；需要时把 GAIN 降到 128x 或缩短 ASTEP；曲线按最大值自动归一化。

**验证**：调整后通道不再削顶，浊度/COD 趋势仍可观察。

---

## 七、心得体会

技术上最大的收获是**把“光学感知”和“联网交互”拆开**：TCS3448 只负责把水变成 12 个数字，STM32 只负责校准和换算，EC200U 只负责把结果送出去。边界清楚后，每一层都可以单独验证——先用 I2C 扫描确认 0x59，再用 AT 确认 eSIM，再用 MQTT 确认手机能收到，问题就不会混在一起。

工程方法上，**空白基线**是这次最关键的一步：没有空白，不同光源、不同环境光下的数据根本不可比；有了 `B[i]`，同样的水在不同时间测出来才能对齐。另一个体会是**不要迷信“标准 API 一定齐全”**：屏幕字库、驱动签名、串口跳线，每一个都可能成为卡点，先做最小探针（扫描 I2C、发一条 AT、点一个像素）比反复猜有效得多。

对这套硬件的评价：UniKnect Gen1 Pro 把 EC200U、eSIM、GNSS、音频、Arduino 接口和传感器集中在一块板上，非常适合快速验证“必须联网”的场景；eSIM 免插卡、上电即驻网，对户外原型很友好。需要改进的是文档口径：扩展板页与套件页对主控/传感器的描述有差异，J308、S502、S501 的作用需要对照原理图确认；建议官方整理一张“跳线/开关速查表”。

下一步计划：

1. 复测 MCU↔EC200U 串口，把 MQTT 发布完全移到设备端，脱离电脑独立运行；
2. 用已知浊度/COD 标准液标定 `k_turb / k_cod / k_comp`，给出误差范围；
3. 增加 254 nm UV 通道或 UV LED + 探测器，提高 COD 精度；
4. 做防水探头/流通池、太阳能 + 锂电池、自动清洗；
5. 接入 GNSS，实现“多点组网 + 污染溯源”；
6. 云端增加历史曲线、超标告警（短信/微信/邮件）。

最终目标：把这样一个节点扔进河道、排口或管网，就能**7×24 小时、原位、实时**地告诉我们——水有没有被污染、污染有多重、发生在哪里。

---

## 附件清单

### 附件清单-代码

代码已开源到 GitHub：

- 代码仓库：https://github.com/ibh4/uniknect-water-quality

- `src/main.py`：板端主程序（光谱采集、屏幕刷新、串口 JSON 输出）；
- `src/tcs3448_test.py`：I2C 扫描与 18 通道寄存器读取自检；
- `src/pc_mqtt_bridge.py`：PC 串口 → MQTT 桥接（原型阶段）；
- `web/spectrum.html` + `web/mqtt.min.js`：手机竖屏网页；
- `docs/PROJECT.md`：项目完整说明（含全部实拍图）；
- `docs/images/`：帖子中引用的 21 张图片。

### 附件清单-原理图与手册

- TCS3448 14 通道多光谱传感器数据手册：https://look.ams-osram.com/m/1c24b057e65ee61e/original/TCS3448-14-Channel-multi-spectral-sensor.pdf
- Quectel UniKnect Gen1 Pro 硬件指导：https://github.com/quectel-develop/uniknect-micropython/blob/master/docs/Quectel_UniKnect_Gen1_Pro_%E7%A1%AC%E4%BB%B6%E6%8C%87%E5%AF%BC_V1.0_Preliminary_20260321.pdf
- QADP-EC200UCNAA-Arduino V1.1 原理图：https://github.com/quectel-develop/uniknect-micropython/blob/master/docs/schematics/QADP-EC200UCNAA-Arduino%20Sch%20V1.1.pdf
- QADP 原理图第 3 页（UART / J308）：https://github.com/quectel-develop/uniknect-micropython/blob/master/docs/schematics/QADP-EC200UCNAA-Arduino%20Sch%20V1.1.pdf#page=3
- Arduino 1.8 寸 TFT 扩展板原理图：https://github.com/quectel-develop/uniknect-micropython/blob/master/docs/schematics/Schematic_Arduino-1.8%27%27-TFT-Shield_2026-01-26.pdf
- Quectel UniKnect Gen1 Pro 测试指导：https://github.com/quectel-develop/uniknect-micropython/blob/master/docs/Quectel_UniKnect_Gen1_Pro_%E6%B5%8B%E8%AF%95%E6%8C%87%E5%AF%BC_V1.1_Preliminary_20260402.pdf
- Quectel UniKnect Gen1 Pro 软件开发指导：https://github.com/quectel-develop/uniknect-micropython/blob/master/docs/Quectel_UniKnect_Gen1_Pro_%E8%BD%AF%E4%BB%B6%E5%BC%80%E5%8F%91%E6%8C%87%E5%AF%BC_V1.1_Preliminary_20260310.pdf

### 附件清单-硬件清单

| 物料 | 型号/规格 | 数量 | 用途 |
|---|---|---|---|
| 主控开发板 | NUCLEO-F413ZH（STM32F413ZHT6） | 1 | 光谱处理、显示、串口 |
| 4G 扩展板 | QADP-EC200UCNAA-Arduino-EVB（EC200U-CN） | 1 | 4G、eSIM、GNSS、电源 |
| 光谱传感器 | TCS3448 14 通道模块 | 1 | 12 波长光谱采集 |
| 本地显示 | Arduino 1.8 英寸 TFT Shield（ST7735） | 1 | 实时曲线 |
| 比色皿 | 石英比色皿 | 1 | 水样盛放 |
| 天线 | LTE 天线、GNSS 天线 | 各 1 | 蜂窝与定位 |
| 电源/线材 | USB 5V、Type-C 数据线、杜邦线 | 若干 | 供电与接线 |

### 附件清单-外观结构件

裸板堆叠实拍见 图 3、图 4、图 12；未制作定制外壳。后续计划：3D 打印支架 + 比色皿槽 + 防水探头外壳。

### 附件清单-演示素材

- 实拍图：图 3、图 4、图 11、图 12、图 16~图 20；
- 本地屏幕曲线：图 16；
- 手机网页截图：图 21；
- 演示视频：待补（建议 30~90 秒：空白 → 清水 → 酱油，手机同步显示）。

### 图片来源说明

- 官方图：图 1、图 2、图 7、图 8、图 15（来自 Quectel / ams OSRAM 官方资料）；
- 自绘示意图：图 5、图 13、图 14（Mermaid 生成）、图 10（SVG 绘制）；
- 实拍图：图 3、图 4、图 6、图 9、图 11、图 12、图 16~图 21。

### 官方入口

- UniKnect Gen1 Pro 产品页：https://www.quectel.com.cn/product/uniknect-gen1-pro%E5%BC%80%E5%8F%91%E5%A5%97%E4%BB%B6
- 移远开发者社区：https://forumschinese.quectel.com/
