# 网络实验

每个可复现实验使用独立的稳定主题目录，包含实验说明、配置和专用脚本。使用[实验模板](../templates/lab.md)记录环境、拓扑、搭建、验证、实际结果和清理方法。

默认目标内核固定为 Linux 6.1.194。每个实验记录实际运行的内核、配置及工具版本，使用其他版本时注明与全书基线的差异。

命名示例：`labs/vlan-aware-bridge/`。示例名不表示该实验已经实现。

当前没有已运行的实验。已编写的最小实验入口如下，均未验证：

| 入口 | 对应内容 |
| --- | --- |
| [基础网络隔离实验](network-basics/README.md) | 第 4—9、11—13 章共用。观察双命名空间直连、TCP 连接与半关闭、Veth 状态、地址及路由变更通知 |
| [IPv4 本地交付与单跳转发实验](ipv4-forwarding/README.md) | 第 13、14 章。用三节点拓扑对照路由器本地应答与转发，比较双侧 MAC、IP 地址和 TTL |
| [IPv4 路由查找实验](routing-lookup/README.md) | 第 29—31 章共用。用两个 Dummy 接口观察本地交付、最长前缀、同前缀度量、标记选表和 `throw` 回退 |

第 1—3 章的基础观察命令和小型抓包示例，以及[第 9 章的 Dummy 与回环对照](../part01-fundamentals/09-veth-dummy-loopback.md)、[第 10 章的 TUN/TAP 生命周期](../part01-fundamentals/10-tun-tap.md)和[第 11 章的 epoll 就绪实验](../part01-fundamentals/11-socket-programming-and-event-driven-io.md)保留在对应章节，均未实际运行。

实验只在自有或授权的隔离 Linux 环境运行；文档维护脚本不会执行这些实验。
