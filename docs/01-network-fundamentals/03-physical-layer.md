# L1 物理层（Physical Layer）

在第 01 章的 `hello` 示例中，主机 A 把 UDP 数据报封装成以太网帧。假设两台主机通过一根双绞线直连，那么这帧数据怎样变成线缆上的电信号，主机 B 又怎样从电信号中恢复出原来的比特？[第 01 章的封装示例](01-network-models-and-encapsulation.md#逐层封装)

## 物理层提供什么服务

物理层为数据链路层提供比特传输服务。它规定如何用电、光或无线电信号表示数据，以及发送端和接收端怎样通过介质传输和恢复这些信号。在以太网中，MAC（介质访问控制）子层负责成帧、MAC 寻址和帧校验，PHY（物理层收发器）负责在比特和介质上的信号之间转换。[ITU-T X.200 第 7.7 节](https://www.itu.int/rec/T-REC-X.200-199407-I/en) · [IEEE 802.3](https://standards.ieee.org/ieee/802/10422/)

```mermaid
flowchart LR
    accTitle: 一帧以太网数据从主机 A 传到主机 B
    tx_mac["发送端 MAC 子层"] -->|比特| tx_phy["发送端 PHY"]
    tx_phy -->|电信号| cable["双绞线"]
    cable -->|电信号| rx_phy["接收端 PHY"]
    rx_phy -->|恢复的比特| rx_mac["接收端 MAC 子层"]
```

接收端 PHY 恢复出帧对应的比特后，MAC 子层根据收到的帧头和数据（含填充）重新计算校验值，再与帧尾的帧校验序列（FCS）比较。[IEEE 802.3](https://standards.ieee.org/ieee/802/10422/)

## 比特如何变成信号

发送端按所用 PHY 的规则编码比特，并把编码结果映射成一串**符号**。一个符号是信号在一个符号周期内可取的一种状态，例如双绞线上的某个电压幅度。接收端先同步到发送端的符号节拍，再根据收到的波形判断每个周期发送了哪个符号，并解码出比特。[Keysight：比特与符号](https://helpfiles.keysight.com/scopes/FlexDCA-PG/Content/Topics/Quick-Start/theory_bits_vs_symbols.htm)

**符号率**表示每秒发送多少个符号，单位是波特（Bd）。**比特率**表示每秒传输多少比特，单位是 bit/s。假设用四种电压幅度分别表示 `00`、`01`、`10`、`11`，每个符号就能携带 2 比特。在这个简化模型中，若每秒发送 100 万个符号，1 MBd 就对应 2 Mbit/s。[Keysight：脉冲幅度调制](https://www.keysight.com/us/en/learn/hubs/high-speed-digital-system-design/pulse-amplitude-modulation-pam4.html)

传输介质会让信号衰减，噪声和相邻线对的串扰也会改变接收端看到的波形。假如接收端把代表 `10` 的电平判成了代表 `11` 的电平，解码后就会出现一个错误比特。链路建立后，信号质量下降仍可能引起误码。**误码率（BER）**可以用测量期间的错误比特数除以总比特数来表示。[Keysight：误码率](https://helpfiles.keysight.com/csg/d9300a/Help/Infiniium-UG/Content/Topics/Measurements/Data_Measurements/Bit_Error_Ratio.htm) · [Microchip LAN8810 数据手册第 3.9.6.2 节](https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/00001870D.pdf#page=29)

## 一条以太网链路如何建立

假设主机 A 和主机 B 都支持 `1000BASE-T`。在全双工模式下，每个方向都可达到 1 Gbit/s，四对双绞线同时承载双向信号，每对线的符号率是 125 MBd。发送端把数据联合编码到四对线上，接收端再联合解码。[IEEE 802.3 第 40 条](https://standards.ieee.org/ieee/802/10422/)

1. **自动协商。** 两端通告各自支持的速率和双工模式，并按标准优先级选择共同支持的工作模式。选定 `1000BASE-T` 后，两端还通过自动协商确定时钟角色，一端以本地时钟发送，另一端从收到的信号恢复时钟。[IEEE 802.3 自动协商解释](https://www.ieee802.org/3/interp/interp-2-0705.pdf)
2. **链路训练。** 协商完成后，两端发送训练用的空闲符号。接收端借此调整均衡器和回波消除器，补偿线缆造成的波形失真，并从接收信号中减去本端发射信号的回波。这一步让收发器适应实际连接的线缆。[Microchip LAN8810 数据手册第 3.9.6.2 节](https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/00001870D.pdf#page=29)
3. **传输数据。** 两端接收器就绪后，PHY 进入正常工作状态，主机 A 才能发出承载 `hello` 的以太网帧。两帧之间，正常工作中的 PHY 仍会发送空闲符号，帮助接收端保持同步。[IEEE 802.3 第 40 条](https://standards.ieee.org/ieee/802/10422/)

## 常见物理层标准与技术

| 标准或技术 | 典型介质 | 规定的内容与用途 |
| --- | --- | --- |
| IEEE 802.3 PHY | 双绞线、光纤 | 规定以太网在不同介质上的信号和收发特性。`1000BASE-T` 使用双绞线，`1000BASE-SX` 使用多模光纤。[IEEE 802.3](https://standards.ieee.org/ieee/802/10422/) |
| IEEE 802.11 PHY | 无线电波 | 规定无线局域网在射频信道上的信号传输方式，包括调制和编码。Wi-Fi 终端与接入点用它在空中交换数据。[IEEE 802.11 工作组](https://ieee802.org/11/abt80211.html) · [IEEE 802.11 OFDM PHY 技术提案](https://www.ieee802.org/11/Documents/DocumentArchives/1998_docs/807257A-Merged%20OFDM%20physical%20layer%20%28Lucent-NTT%29.pdf) |
| RS-232 | 铜缆 | 点对点串行通信接口标准，规定信号电平和接口信号的含义，常用于设备的串行控制台。[Texas Instruments RS-232 接口说明](https://www.ti.com/lit/an/slla607/slla607.pdf) |
| DSL（数字用户线路） | 电话铜双绞线 | 利用用户到运营商之间已有的电话线提供宽带接入。ADSL 是其中一种，下行速率通常高于上行速率。[ITU-T G.992.1](https://www.itu.int/itu-t/recommendations/rec.aspx?lang=en&rec=4718) |
| PON（无源光网络） | 光纤 | 用无源光分路器把运营商侧的一段光纤分成通往多个用户的支路，各用户共享分路器上游的光纤。常用于光纤到户。[ITU-T L.250](https://www.itu.int/epublications/publication/itu-t-l-250-2024-01-topologies-for-optical-access-network) · [ITU-T G.984.2](https://www.itu.int/rec/T-REC-G.984.2-201908-I/en) |
| SONET / SDH | 光纤 | 同步光纤传输标准，规定传输速率、帧结构和复用方式，将多路低速业务复用到高速传送链路上。[ATIS-0900105](https://webstore.ansi.org/standards/atis/atis09001052015s2025) · [ITU-T G.707](https://www.itu.int/ITU-T/recommendations/rec.aspx?lang=en&rec=8981) |
