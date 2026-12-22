# 参考资料索引

仅登记已使用或明确计划使用的一手资料，并区分查阅、源码核对和实验验证状态。

- [Linux 内核与系统接口](kernel.md)
- [RFC 与协议资料](rfcs.md)
- [用户空间与嵌入式项目](projects.md)

各章列出实际使用的资料；本目录用于统一检索，不代替章内引用。默认保存索引和必要的阅读说明，不复制完整第三方源码或文档。

## 现实网络

2026-12-22 查阅以下资料，核对第六篇[从家庭网络到云服务器的 HTTPS 访问全程](../part06-advanced-networking/topics/home-to-cloud-service-path.md)。RFC 收录于[协议索引](rfcs.md)。云厂商与网络服务商文档为在线版本，未固定版本。

- 固定宽带的以太网汇聚、IPoE 与光接入参考 [Broadband Forum TR-101 Issue 2](https://www.broadband-forum.org/pdfs/tr-101-2-0-0.pdf) 和 [TR-156 Issue 4](https://www.broadband-forum.org/pdfs/tr-156-4-0-0.pdf)。
- 独立组网的 5G 用户面参考 [3GPP TS 23.501 V18.11.0](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.11.00_60/ts_123501v181100p.pdf)。
- ASN 分配、运营商登记和路由观测参考 [IANA ASN 登记](https://www.iana.org/assignments/as-numbers/as-numbers.xhtml)、[APNIC AS4134](https://wq.apnic.net/apnic-bin/whois.pl?form_type=advanced&searchtext=AS4134)、[AS4837](https://wq.apnic.net/apnic-bin/whois.pl?form_type=advanced&searchtext=AS4837)、[AS9808](https://wq.apnic.net/apnic-bin/whois.pl?form_type=advanced&searchtext=AS9808) 与 [RIPE NCC BGP State](https://stat-ui.stat.ripe.net/docs/data-api/api-endpoints/bgp-state)。
- 对等互联、转接和边缘缓存参考 [Internet Society 互联网互联说明](https://www.internetsociety.org/policybriefs/internetinterconnection/) 和 [Cloudflare CDN 说明](https://www.cloudflare.com/en-ca/learning/cdn/what-is-a-cdn/)。
- AWS 子网、路由和虚拟网卡参考 [VPC 子网](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)、[VPC 路由表](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html) 和 [弹性网络接口](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-eni.html)。
- AWS 公网接入和访问控制参考 [互联网网关](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html)、[网络 ACL](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)、[安全组](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html)、[NAT 网关](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html)、[应用负载均衡器](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html) 和 [目标组健康检查](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)。
- 阿里云的公网地址映射与实例网络策略参考 [ECS 绑定 EIP](https://help.aliyun.com/zh/ecs/user-guide/associate-or-disassociate-an-eip) 和 [ECS 安全组](https://help.aliyun.com/zh/ecs/user-guide/security-group-rules/)。

[技术基线](../docs/version-baseline.md) · [全书目录](../SUMMARY.md)
