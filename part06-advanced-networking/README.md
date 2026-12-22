# 第六篇：Linux 高级网络：代理、互联与可编程数据平面

## 本篇定位

系统组织 QoS、隧道、代理、异地组网、可编程网络、虚拟化和性能分析，重点理解机制与架构。

## 前置知识

第一、三、四篇提供主要基础，第五篇源码可按需查阅。

## 内容边界

本篇复用路由、NAT 和 TUN 等基础；代理与异地组网各自形成连续章节群；具体路由器产品集成进入第七篇。

## 阅读入口

第 75—120 章共 46 章，已完成 V0.3 技术原理扩写和逐章复核。章序与章节链接统一在[全书目录](../SUMMARY.md)维护。

第一次阅读可从[第 75 章](75-traffic-control-and-actions.md)开始。排查具体问题时，可以先明确自己观察的是一个包、一条连接，还是一次跨站点请求。

| 问题 | 阅读入口 |
| --- | --- |
| 上传占满后，交互请求在哪里等待 | [队列与整形](76-queueing-shaping-and-aqm.md)和[分类与故障注入实验](../labs/traffic-control/README.md) |
| 客户端连接 B，为什么 R 的进程能接收 | [连接与 TLS 边界](82-proxy-architecture-and-tls.md)、[透明接入对照实验](../labs/proxy-ingress/README.md)与[TUN 代理](89-tun-proxy-and-userspace-stacks.md) |
| 隧道握手正常，为什么业务仍然不通 | [内外层路由](78-overlay-underlay-and-tunnel-forwarding.md)、[双端隧道实验](../labs/site-tunnel/README.md)与[跨站点路由](106-cross-site-routing-addressing-and-dns.md) |
| 节点在线，怎样区分直连和中继 | [连接候选](99-stun-turn-and-ice.md)、[协调服务](102-tailscale-and-headscale.md)和[直连率口径](107-remote-networking-labs-and-troubleshooting.md) |
| 网卡有计数，为什么常规抓包看不到 | [XDP](109-xdp-and-af-xdp.md)、[虚拟机网络](114-virtio-vhost-and-sriov.md)、[用户空间数据平面](117-dpdk-vpp-and-userspace-dataplanes.md)与[丢包定位](120-packet-loss-retransmission-and-latency.md) |

离线复核覆盖算例、Shell 与 Python 示例、只读源码检索和实验代码的模拟分支。Linux 网络实验及性能测量未验证。软件版本、归档比对和检查范围见[版本基线](../docs/version-baseline.md)与[参考资料](../references/README.md)。

## 现实网络

沿着一次 HTTPS 请求阅读[从家庭网络到云服务器的 HTTPS 访问全程](topics/home-to-cloud-service-path.md)，逐步看电脑如何解析域名、家用网关和运营商如何转发、云平台如何把连接交给应用，以及响应如何回到浏览器。

[返回项目首页](../README.md)
