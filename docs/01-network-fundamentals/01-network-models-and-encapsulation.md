# 网络分层模型与复用、分解和封装

## OSI 七层模型

OSI（开放系统互连）参考模型将网络通信划分为七层。每层使用下层提供的服务，并为上层提供服务。下表按从上到下的顺序列出各层职责。参见 [ITU-T X.200](https://www.itu.int/rec/T-REC-X.200-199407-I/en)。

| 层级 | 名称 | 作用 |
| --- | --- | --- |
| 第 7 层 | 应用层（Application Layer） | 为应用进程提供网络服务，例如文件传输和消息交换。 |
| 第 6 层 | 表示层（Presentation Layer） | 协商和转换数据表示，例如字符编码和数据序列化格式，使通信双方能以一致的方式解释数据。 |
| 第 5 层 | 会话层（Session Layer） | 建立、管理和结束会话，控制对话过程，并可设置同步点以便恢复。 |
| 第 4 层 | 传输层（Transport Layer） | 在端系统之间提供端到端的数据传输，根据服务类型处理分段、重组、流量控制和可靠交付。 |
| 第 3 层 | 网络层（Network Layer） | 提供跨网络的寻址、路由选择和分组转发。 |
| 第 2 层 | 数据链路层（Data Link Layer） | 在一段链路上以帧为单位传输数据，处理成帧、链路寻址和差错检测。 |
| 第 1 层 | 物理层（Physical Layer） | 规定传输介质、信号和接口如何承载比特，例如用电信号、光信号或无线电波传输比特。 |

## TCP/IP 四层模型

TCP/IP 模型描述互联网协议族的分层结构。本章沿用 RFC 1122 的四层划分。下表的 OSI 列按职责给出近似对应关系。参见 [RFC 1122 第 1.1.3 节](https://www.rfc-editor.org/rfc/rfc1122.html#section-1.1.3)。

| TCP/IP 层级 | 作用 | 协议或技术示例 | 大致对应的 OSI 层级 |
| --- | --- | --- | --- |
| 应用层（Application Layer） | 定义应用之间交换的消息格式、含义和交互规则。 | HTTP、DNS | 应用层、表示层和会话层 |
| 传输层（Transport Layer） | 为应用端点提供端到端传输。TCP 提供可靠、有序的字节流，UDP 提供数据报传输。 | TCP、UDP | 传输层 |
| 网际层（Internet Layer） | 用 IP 地址标识源和目的，通过路由选择和逐跳转发将 IP 数据报送往目的网络。 | IPv4、IPv6、ICMP | 网络层 |
| 链路层（Link Layer） | 在直连网络上将数据送到下一跳，涉及帧格式、介质访问和信号传输。 | 以太网、Wi-Fi | 数据链路层、物理层 |

在 TCP/IP 协议栈中，数据表示和会话管理等功能可以由应用协议或应用使用的库实现。把 TCP/IP 的链路层进一步拆成数据链路层和物理层，就得到常见的五层教学模型。

## 跟踪一个 UDP 数据报

主机 A 和主机 B 位于同一个以太网和 IPv4 子网 `192.0.2.0/24`。A 从 `192.0.2.10:53000` 向 B 的 `192.0.2.20:9000` 发送一份 UDP 数据报，应用数据是 5 字节的 ASCII 字符串 `hello`。示例使用无 VLAN 标签的 Ethernet II 帧，IPv4 首部无选项，数据报无需分片。

### 发送端复用

多个应用可以通过各自的套接字共用 UDP，UDP 和 TCP 又可以共用 IPv4。多个上层数据流共享同一个下层传输服务，这就是**复用**。图中的粗箭头对应这份 `hello` 数据报的发送路径。

```mermaid
flowchart TB
    accTitle: 发送端复用
    sender["应用 A · UDP 源端口 53000"] ==> udp["UDP"]
    other["其他应用 · 另一个 UDP 套接字"] --> udp
    udp ==>|"协议号 17"| ip["IPv4"]
    tcp["TCP"] -->|"协议号 6"| ip
```

### 逐层封装

发送时，下层把上层交来的数据作为自己的载荷，并加上本层的控制信息。这一过程称为**封装**。图中方括号表示各部分在报文中的排列顺序。

```mermaid
flowchart TB
    accTitle: 从应用数据到以太网帧
    data["应用数据 · 5 字节<br/>[hello]"]
    udp["UDP 数据报 · 13 字节<br/>[UDP 首部][hello]"]
    ip["IPv4 数据报 · 33 字节<br/>[IPv4 首部][UDP 数据报]"]
    frame["以太网帧 · 64 字节<br/>[以太网首部][IPv4 数据报][填充][FCS]"]
    data --> udp --> ip --> frame
```

1. **UDP** 添加 8 字节首部，写入源端口 `53000`、目的端口 `9000`、长度 `13` 和校验和字段。UDP 长度包含自己的首部和应用数据。参见 [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)。
2. **IPv4** 添加 20 字节首部，写入源地址 `192.0.2.10`、目的地址 `192.0.2.20` 和协议号 `17`（UDP）。IPv4 总长度是 33 字节，包含 IPv4 首部和整个 UDP 数据报。参见 [RFC 791](https://datatracker.ietf.org/doc/html/rfc791) 和 [IANA 协议号表](https://www.iana.org/assignments/protocol-numbers/protocol-numbers.xhtml)。
3. **以太网** 添加 14 字节首部，填入源和目的 MAC 地址以及 EtherType `0x0800`（IPv4）。本例两台主机在同一链路，目的 MAC 地址就是 B 的 MAC 地址。33 字节的 IPv4 数据报需要补 13 字节，达到以太网数据字段的最小长度 46 字节，再加上 4 字节帧校验序列（FCS）。填充属于以太网帧，IPv4 总长度仍是 33 字节。参见 [RFC 894](https://www.rfc-editor.org/rfc/rfc894.html)。

以太网帧交给物理层，由物理层将比特转换为信号，在介质上传输。

### 接收端分解与解封装

接收端逐层解析首部，取出内层数据，这就是**解封装**。每层还根据本层字段决定将内层数据交给哪个协议或套接字，这就是**分解**（demultiplexing，也称解复用）。

```mermaid
flowchart TB
    accTitle: 接收端分解
    frame["以太网"] ==>|"EtherType 0x0800"| ip["IPv4"]
    ip ==>|"协议号 17"| udp["UDP"]
    ip -->|"协议号 6"| tcp["TCP"]
    udp ==>|"目的端口 9000"| receiver["应用 B 收到 hello"]
    udp -->|"其他目的端口"| other["其他匹配的 UDP 套接字"]
```

1. **链路层**根据 EtherType `0x0800` 把帧的载荷交给 IPv4。IPv4 按总长度字段读取 33 字节，因此以太网填充不会进入 UDP 数据报。
2. **IPv4 层**确认目的地址属于本机，然后根据 `Protocol = 17` 把载荷交给 UDP。此时正好取出 13 字节的 UDP 数据报。
3. **UDP 层**根据目的 IP 地址 `192.0.2.20` 和目的端口 `9000` 查找匹配的套接字。若套接字指定了远端，匹配还要考虑源 IP 地址和源端口。应用 B 从匹配的套接字读取 5 字节的 `hello`。参见 [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html) 和 [RFC 1122 第 4.1 节](https://www.rfc-editor.org/rfc/rfc1122.html#section-4.1)。
