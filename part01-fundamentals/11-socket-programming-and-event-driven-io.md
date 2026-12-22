# 第 11 章 Socket 编程与事件驱动网络 I/O

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 TCP 关闭通知、epoll 就绪与重新入列。
> 软件与文档版本：Linux man-pages 在线手册，Python 3.9.25 接口文档。
> 实验状态：未验证。

## 1. 概述

服务端同时维护多条 TCP 连接。客户端 A 只发来了半条请求，客户端 B 已经发完。如果程序一直等 A 的剩余字节，B 就得一起等待。

事件驱动的做法是为每条连接保留处理进度，把暂时无法推进的操作交回事件循环。理解这种写法，需要分清**描述符就绪、一次读写完成、应用消息完整**这三个条件。

## 2. 基本概念

套接字（Socket）是程序使用通信协议的端点。在 Linux 中，应用通过文件描述符（FD）引用它。以 IPv4 为例，普通 TCP 使用 `AF_INET` 与 `SOCK_STREAM`，普通 UDP 使用 `AF_INET` 与 `SOCK_DGRAM`。

| 角色 | 典型调用顺序 | 关键区别 |
| --- | --- | --- |
| TCP 服务端 | `socket → bind → listen → accept` | 原 FD 继续监听，`accept()` 返回新的已连接 FD，用它读写 |
| TCP 客户端 | `socket → connect → send/recv` | 可以让内核选择本地地址与临时端口 |
| UDP 收发端 | `socket → bind → recvfrom/sendto` | 接收端常绑定固定端口，不做 `listen` 和 `accept`，一次接收面对一个数据报 |

阻塞调用可能等待条件满足。非阻塞模式（`O_NONBLOCK`）下，暂时无法读写通常返回 `-1`，并把 `errno` 置为 `EAGAIN` 或 `EWOULDBLOCK`。I/O 多路复用让一个线程可以等待多个 FD 的就绪状态。协议服务的差异见[第 3 章](03-ethernet-ip-tcp-udp-overview.md)。

## 3. 工作原理

### 3.1 把字节流还原成消息

设自定义协议用两个字节的大端整数表示后续消息体长度，接收缓冲先后得到以下片段。这里是格式推演。

```text
第一次  00 05 68 65
第二次  6c 6c 6f 00 02 6f 6b
```

第一次读出长度 5，却只有两个正文字符 `he`。程序保留这四个字节。第二次追加后，先取走长度字段及 `hello`，剩余字节又完整组成 `ok`。解析器每得到一条完整消息就继续尝试解析下一条，遇到半条时保存进度。

实际程序应先检查长度上限，再分配空间。若对端结束发送时还剩半条消息，按应用协议报告截断。[共用 TCP 示例](../labs/network-basics/tcp_peer.py)采用另一种简单约定，每个方向用流结束（EOF）界定一次消息，适合演示[第 4 章](04-tcp-connections-and-congestion-control.md)的半关闭。

### 3.2 根据调用结果推进状态

| 事件或返回值 | 下一步 |
| --- | --- |
| 监听 FD 可读 | 尝试 `accept4()`，给新连接建立独立状态，监听 FD 继续保留 |
| 非阻塞 TCP `connect()` 报 `EINPROGRESS` | 等待完成事件，检查 `getsockopt(SOL_SOCKET, SO_ERROR)`，调用成功且错误值为 0 才表示连接成功 |
| `recv()` 返回正数 | 只追加实际返回的字节数，尝试解析消息 |
| 请求读取正长度的 TCP `recv()` 返回 0 | 对端发送方向已结束，检查残留输入，按协议决定是否发完响应再关闭 |
| `send()` 只接受部分字节 | 记录发送偏移，稍后只发余下部分，避免重复发送 |
| 读写暂时报 `EAGAIN` | 保留进度，等相应方向再次就绪 |
| 调用被信号中断而报 `EINTR` | 依调用语义和剩余超时时间决定是否重试，其他错误按连接状态处理 |

零长度 UDP 数据报合法，不能套用 TCP 的 EOF 判断。Linux 上普通 `accept()` 返回的新 FD 不继承监听 FD 的 `O_NONBLOCK`，可通过 `accept4(..., SOCK_NONBLOCK | SOCK_CLOEXEC)` 显式设置。监听 FD 本身也应设为非阻塞，避免就绪条件在调用前已经变化。

### 3.3 写事件和背压

假设要发送 1000 字节，第一次 `send()` 接受了 600 字节，第二次返回 `EAGAIN`。应保留从偏移 600 开始的 400 字节，关注可写事件。待全部交给内核后，若没有其他写任务，取消可写关注，避免反复收到无事可做的就绪通知。

慢客户端会让待发队列不断增长。可以给每个连接设置缓冲上限，到达高水位时暂停上游读取，降到低水位后恢复，这种向数据来源传递压力的做法称为背压（Backpressure）。还应设置连接和请求期限，防止长期占用资源。

例如第 3.1 节里，A 的输入缓冲只有 `he`，B 已经发来完整的 `ok`。事件循环处理完 A 当前可读的内容后，把那半条消息留在 A 的输入缓冲，随即处理 B。B 的响应若遇到部分写入，只更新 B 的发送偏移。每次进入循环都按有进展的连接推进，无需等 A 先发完。为了避免某个持续有数据的连接独占线程，可以为每轮限定处理量，并将尚未读尽的连接放回程序自己的待处理队列。

对端执行 `shutdown(SHUT_WR)` 时，可以用 `EPOLLRDHUP` 辅助识别流式 Socket 的接收方向关闭。通知到达时，之前发送的字节可能还在缓冲区内。应继续读取到 EOF，再按应用协议核对是否收到完整消息。如果协议允许对半关闭的连接响应，可以继续发送并在待发队列清空后结束本端写方向。见 [epoll_ctl(2)](https://man7.org/linux/man-pages/man2/epoll_ctl.2.html)与 [第 4 章](04-tcp-connections-and-congestion-control.md)。

### 3.4 一次可读事件能消化多少工作

设 A 在事件循环处理 B 时分两次写入，A 的接收队列已积累两条完整消息。就绪事件只表示此刻尝试读取可能有进展，应用不能把通知次数当作消息数。如果边沿触发的处理程序只取走第一条就回去等待，而队列持续可读，余下数据可能一直没有新的边沿来唤醒它。

一种处理方式是用非阻塞读取直到 `EAGAIN`，在自己的缓冲中逐条解析。若为公平性设置每轮字节预算，也可以在用完预算后把 A 放入程序自己的就绪队列，等处理过 B 再继续读 A。这里有两个独立进度，内核记录端点是否就绪，应用记录哪一路连接仍有未处理的字节。丢掉后者会让“数据已到却不响应”看起来像网络故障。

## 4. Linux 实现概览

| 接口 | 怎样描述关注的 FD |
| --- | --- |
| `select()` | 每次传入描述符集合，返回时集合被改写，受集合容量限制 |
| `poll()` | 每次传入数组，分别填写关注事件和读取返回事件 |
| `epoll` | 用 `epoll_create1()` 创建实例，`epoll_ctl()` 增删或修改关注项，`epoll_wait()` 取得就绪事件 |

Linux 的 `epoll` 默认采用水平触发（Level Triggered，LT）。数据仍可读时，再次等待仍可能得到可读事件。启用 `EPOLLET` 后采用边缘触发（Edge Triggered，ET）。若只读一部分就回去等待，剩余数据可能一直得不到新的提醒。

常见 ET 写法是配合非阻塞 FD，循环接受连接或读写，直到暂时无法继续、EOF、错误或待发数据耗尽。若为公平性限制单轮处理量，需主动安排未完成任务继续运行。收到挂断事件时也可能有未读数据。具体条件见 [epoll(7)](https://man7.org/linux/man-pages/man7/epoll.7.html) 和 [epoll_ctl(2)](https://man7.org/linux/man-pages/man2/epoll_ctl.2.html)。

ET 与 `EPOLLONESHOT` 可以分别设置。ET 决定还有数据时是否因持续就绪而再次通知。使用 `EPOLLONESHOT` 后，返回一次事件就禁用该关注项，应用需要通过 `epoll_ctl(EPOLL_CTL_MOD)` 重新启用。采用一次性通知的线程池可在工作线程交回连接状态后重启关注，避免把重新注册时机留给多个线程竞争。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 已核对的内容 |
| --- | --- |
| [`net/socket.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/socket.c?h=v6.1.194) | Socket 系统调用入口，`accept` 和 `accept4` 传给 `__sys_accept4()` 的标志不同 |
| [`fs/eventpoll.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/fs/eventpoll.c?h=v6.1.194) | `ep_poll_callback()` 与就绪列表，返回事件时分别处理一次性禁用、LT 重新入列和 ET |
| [`net/ipv4/tcp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp.c?h=v6.1.194) | `tcp_poll()` 根据接收方向关闭标志报告可读与 `EPOLLRDHUP` |

## 6. 基础实验

在隔离 Linux 6.1.194 虚拟机中使用带 `select.epoll` 的 Python 3。普通用户即可执行。用一对本地流式 Socket 隔离就绪行为，不占用 TCP 端口。刻意只读一个字节，第二次立即查询，中间不再写入或关闭发送端。

```sh
python3 - <<'PY'
import select
import socket

for mode, extra in (("LT", 0), ("ET", select.EPOLLET)):
    reader, writer = socket.socketpair()
    with reader, writer, select.epoll() as ep:
        reader.setblocking(False)
        ep.register(reader.fileno(), select.EPOLLIN | extra)
        writer.sendall(b"AB")
        if not ep.poll(1):
            raise TimeoutError("首次等待超时")
        first = reader.recv(1)
        ready = bool(ep.poll(0))
        second = reader.recv(1)
        print(mode, first, ready, second)
PY
```

**预期结果**是两次都能依次读到 `A`、`B`。中间的 `ready` 在 LT 下预期为真，在没有新写入的 ET 下预期为假。最后一次主动读取用于检验缓冲区里是否还有数据。生产代码应按上一节处理，不能依赖第二次通知。

**未验证**。上下文退出时关闭 epoll 实例和 Socket，无需删除配置。要观察真正的 TCP 监听、连接与半关闭，另按[基础网络隔离实验](../labs/network-basics/README.md)运行并清理。

## 7. 本章小结

一次就绪通知可能对应半条消息，也可能对应多条。处理程序依据实际返回的字节数推进该连接的读写偏移，按应用协议决定何时交付消息。边沿触发模式下，提前用完本轮预算的连接要保留在程序的待处理队列中，否则已经可读的余量可能一直等不到新的边沿。

## 8. TODO

- [ ] 在基线环境记录 LT 与 ET 的二次就绪差异，补充慢读端触发部分写入的对照。

## 9. 参考资料

- [accept(2)](https://man7.org/linux/man-pages/man2/accept.2.html)、[connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html)、[recv(2)](https://man7.org/linux/man-pages/man2/recv.2.html)、[send(2)](https://man7.org/linux/man-pages/man2/send.2.html)。
- [select(2)](https://man7.org/linux/man-pages/man2/select.2.html)、[poll(2)](https://man7.org/linux/man-pages/man2/poll.2.html)、Python 3.9 的 [select](https://docs.python.org/3.9/library/select.html) 和 [socket](https://docs.python.org/3.9/library/socket.html) 文档。
- 2026-12-18 补核 epoll 的事件交付与 TCP 关闭通知。统一索引见[系统接口](../references/kernel.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](10-tun-tap.md) · [下一章](12-netlink-fundamentals.md)
