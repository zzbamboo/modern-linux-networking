# 附录与查询入口

| 想查什么 | 从哪里开始 |
| --- | --- |
| FDB、FIB、邻居表分别解决什么问题 | [术语表](glossary.md)按主题列出缩写、全称与讲解章节 |
| 怎样对照入口、出口和连接状态 | [命令速查](command-reference.md)按观察目标列出查询命令及配套拓扑 |
| 怎样从现象找到定义和处理入口 | [源码索引](source-index.md)按问题关联固定版本的源文件和讲解章节 |

例如，网关已经查到出口，下一跳仍然不可达。可以先在[第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md)区分路由结果和邻居映射，再按[双栈实验](../labs/dual-stack-routing/README.md)对照两个方向的邻居记录，最后到[第 65 章](../part05-kernel-networking/65-neighbor-state-machine.md)查看等待解析的包如何处理。

[全书目录](../SUMMARY.md) · [版本基线](../docs/version-baseline.md) · [参考资料](../references/README.md)
