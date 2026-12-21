# 第 57 章 Socket、`struct sock` 与协议族注册

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：内核源码同基线，TCP 观察复用 iproute2 `v6.1.0` 和 Python 3 示例。
> 实验状态：Linux 实验未验证。

## 1. 概述

应用调用 `socket(AF_INET, SOCK_STREAM, 0)`，没有显式指定 TCP。内核在哪一步选中 TCP？为什么之后调用同一个 `sendmsg()`，数据报套接字却会走 UDP？可对照 [第 11 章](../part01-fundamentals/11-socket-programming-and-event-driven-io.md)的编程接口阅读。

## 2. 从描述符到协议对象

下图表示普通用户进程创建 IPv4 套接字后的对象关联，省略文件系统中间层与其他引用。

```mermaid
flowchart LR
    F["文件描述符"] --> I["struct file"]
    I --> S["struct socket"]
    S -->|ops| O["struct proto_ops"]
    S -->|sk| K["struct sock"]
    K -->|sk_prot| P["struct proto"]
```

`struct socket` 提供面向文件和系统调用的操作入口，`struct sock` 保存队列、状态及所属网络空间等协议相关信息。TCP 还在此基础上扩展序号、窗口等字段。文件描述符只在对应的描述符表里有意义。

## 3. 三次选择分别发生在哪里

1. **按协议族找创建方法。** `sock_register()` 注册协议族。`__sock_create()` 分配通用对象，找到协议族后调用 `pf->create`。IPv4 的 `inet_family_ops` 将它指向 `inet_create()`。
2. **按类型与协议选操作表。** `inet_create()` 按类型遍历相应的 `inetsw` 项。普通流套接字传协议 0 时可匹配 TCP，数据报套接字默认匹配 UDP。它取出 `ops` 与 `prot`，经 `sk_alloc()` 和 `sock_init_data()` 建立关联。用户创建路径再用 `sock_map_fd()` 安装描述符。
3. **发送时按已有对象分派。** 两种套接字都可经过 `inet_sendmsg()`。它完成准备后，按 `sk->sk_prot->sendmsg` 分别走 `tcp_sendmsg()` 或 `udp_sendmsg()`。

反方向收包时，IP 层按协议号找接收处理程序，再由传输层定位端点。这个注册入口是 `inet_add_protocol()`，与创建时查找的 `inet_register_protosw()` 分工不同。

### 监听描述符与接受到的新描述符

设服务进程监听 `192.0.2.2:39004`。普通 TCP 握手完成后，监听的协议对象可有一个等待接受的已连接子对象。一次 `accept()` 在文件接口侧准备新的套接字和文件，`inet_accept()` 经监听对象的 `sk_prot->accept` 取出子对象，再把子对象关联给新的 `struct socket`。成功返回的描述符和监听描述符分别引用不同的文件及协议对象。详见[TCP 握手与接收队列](69-tcp-stack-and-congestion-control-internals.md)。

监听对象可以继续接受其他连接。同一本地端口出现在多个 `ss` 条目中时，可用状态与远端地址、端口区分。若应用关闭监听描述符，已经成功接受且仍由应用持有的已连接套接字保有自己的引用。若通过 `dup()` 复制一个描述符，两个描述符则共享同一文件，关闭其中一个只释放该描述符的引用。

从接收方向找不到某条连接时，应先看实际命名空间、协议和端点匹配。创建时的默认协议选择只发生一次，之后应用可以在同一个文件操作入口发送，但内核仍按当前对象的协议操作表分派。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`include/linux/net.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/net.h?h=v6.1.194#n115)、[`include/net/sock.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/sock.h?h=v6.1.194#n360) | 通用套接字、协议对象和操作指针 |
| [`net/socket.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/socket.c?h=v6.1.194#n1479)、[`net/core/sock.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/sock.c?h=v6.1.194#n2120) | 协议族创建、文件映射与协议对象初始化 |
| [`net/ipv4/af_inet.c` 第 245 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n245)、[`net/ipv4/af_inet.c` 第 1160 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n1160) | 创建匹配、静态协议表、发送和接收注册 |
| [`net/socket.c` 的接受入口](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/socket.c?h=v6.1.194#n1954)、[`inet_accept()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n764) | 新文件对象与已连接子套接字的关联 |

## 5. 基础验证

在内核源码根目录比较注册表与发送入口。

```sh
sed -n '832,842p;1160,1178p' net/ipv4/af_inet.c
grep -nE 'inet_add_protocol|inet_register_protosw' net/ipv4/af_inet.c
```

**预期结果**为表中两行分别组合 `inet_stream_ops` 与 `tcp_prot`、`inet_dgram_ops` 与 `udp_prot`。再按[基础网络隔离实验](../labs/network-basics/README.md)观察 TCP 监听与已连接套接字，比较同一本地端口对应的不同对端和状态，按原步骤退出程序并清理。`ss` 只能帮助识别端点，不能直接证明调用了哪张操作表。

## 6. 本章小结

协议族决定怎样创建，类型和协议决定绑定哪组方法，已创建的对象决定发送时怎样分派。

## 7. TODO

- [ ] 在目标 Linux 上记录监听、等待接受与成功接受三阶段的端点快照，核对描述符与协议对象的对应关系。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](56-skbuff-page-pool-and-memory.md) · [下一章](58-netlink-and-rtnetlink-internals.md)
