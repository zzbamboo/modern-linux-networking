# 第 106 章 跨站点路由、地址冲突与 DNS 服务发现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，BIND `9.18.32`，Python 3.9 `ipaddress`。
> 实验状态：已在 macOS 上用 Python 3.9.6 通过离线地址断言，Linux 网络实验未验证。

## 1. 概述

家里和办公室都使用 `192.168.1.0/24`，两边还恰好各有一台 `192.168.1.20`。隧道建立只解决了网关间的承载问题；要让同一客户端同时访问两台设备，必须在某处为它们提供不同的选路信息。本章看三种消除歧义的方法，以及 DNS 服务发现如何配合。

## 2. 为什么地址冲突是「选路」问题

IP 路由表只能按最长前缀选一个下一跳，无法同时表示「两个站点各有一个 `192.168.1.20`」。路由度量只能做选择，不能表达两个同时存在的相同目标。所以必须在「名称 → 唯一地址 → 唯一路由」这条链上提前消除歧义。

## 3. 三种消除歧义的方法

| 方案 | 如何区分目标 | 需要同步的状态 |
| --- | --- | --- |
| 重新编号 | 使站点拥有不重叠的前缀 | DHCP、静态地址、路由、DNS 和访问控制 |
| 分离路由域 | 用 VRF、命名空间或不同入口确定站点 | 应用如何选择路由域，哪些服务允许跨域 |
| 映射到唯一别名 | 为一个站点分配独立可达的别名前缀 | 双向转换、返回路径、地址日志和分域 DNS |

更具体的主机路由可以把一个地址指向远端，却会遮住本地同地址主机。隔离模型见[第 33 章](../part03-layer3/33-vrf.md)，地址转换见[第 42 章](../part04-linux-router/42-nat-and-hairpin.md)。

## 4. 从服务名一直追到回程

为两站使用不同名称，例如 `nas.home.example.test` 与 `nas.office.example.test`。办公室视图可以返回专用别名，接入网关再把别名转换为站内地址。若后端无法路由回客户端，需补回程路由或明确采用源转换并接受来源信息变化。

DNS 服务发现（DNS-SD）可通过 PTR 枚举服务，再用 SRV、TXT 及 A/AAAA 取得实例、端口、属性和地址。多播 DNS（mDNS）常限于本链路，三层隧道不会自然扩展发现范围。

### 把办公室别名送到真实设备

本例为办公室保留 `10.203.1.0/24` 作为别名。家中查 `nas.office.example.test` 得到 `10.203.1.20`，本地路由可用唯一前缀将它送过隧道；办公室网关将目的改写为 `192.168.1.20`，后端的回复再通过同一转换状态返回，客户端看到的对端仍是别名。

若家中客户端也是办公后端视为本地直连的 `192.168.1.0/24`，只做目的转换时，办公后端可能直接 ARP 查找那个源地址。可为该路径建立独立且无冲突的源前缀，或在办公室网关按约定做源转换以引导回程。

## 5. 局限

- **别名需全程一致**：DNS-SD 的 SRV 指向的主机若解析回冲突地址，A 记录重写也无用。
- **回程是隐藏门槛**：目的转换解决「去」，源转换或回程路由解决「回」，二者缺一不可。
- **重新编号成本高**：需同步 DHCP、静态地址、路由、DNS 与访问控制。

## 6. 基础验证

以下只检查规划前缀是否重叠，可在仓库外直接执行：

```python
from ipaddress import ip_network

home = ip_network("192.168.1.0/24")
office = ip_network("192.168.1.0/24")
alias = ip_network("10.203.1.0/24")
assert home.overlaps(office)
assert not any(alias.overlaps(site) for site in (home, office))
```

在隔离站点另用 `dig nas.office.example.test A` 和 `ip route get 10.203.1.20` 核对名称与路由。**预期结果**为按上述映射规划返回别名，选路指向负责转换的网关。

## 7. 本章小结

先让名称和路由上下文能唯一指向目标，再确认转换与回程。服务发现成功后还要验证记录中的地址能否到达。

## 8. TODO

- [ ] 加入双栈站点的 AAAA 记录、分域缓存和漫游客户端验证。

## 9. 参考资料

- 协议规范 · [RFC 6762](https://www.rfc-editor.org/rfc/rfc6762.html)、[RFC 6763](https://www.rfc-editor.org/rfc/rfc6763.html)、[RFC 9499](https://www.rfc-editor.org/rfc/rfc9499.html)。
- 项目与工具 · [Python 3.9 ipaddress](https://docs.python.org/3.9/library/ipaddress.html)、[BIND 9.18.32 工具手册](https://bind9.readthedocs.io/en/v9.18.32/manpages.html)、[`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](105-sd-wan-and-multisite-networking.md) · [下一章](107-remote-networking-labs-and-troubleshooting.md)
