# 第 108 章 eBPF 执行模型、Verifier、Map 与开发工具链

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：采用 Linux `v6.1.194` 随树 libbpf 和 bpftool 文档，编译器与实机工具版本待记录。
> 实验状态：已在 macOS 上执行本章只读源码检索，Linux 加载与挂接未验证。

## 1. 概述

扩展伯克利包过滤器（eBPF）让内核在指定位置执行经过检查的程序。同一段 C 代码换一个挂点，能读取的字段、允许调用的辅助函数（Helper）和返回值含义都可能改变。本章看一段程序从编译、加载、验证到挂接的完整链路。

## 2. 为什么需要 Verifier 与 Map

eBPF 允许在内核里注入用户提供的代码，因此必须保证它安全：不能越界读内存、不能死循环、不能访问未授权状态。验证器（Verifier）负责在加载前静态证明这些性质。Map 则提供程序与用户空间、程序与程序之间的持久状态，让「一次运行」的统计能跨包累积。

## 3. 加载、验证与挂接

1. 常见工具链用 Clang/LLVM 将受约束的 C 程序编译为含 BPF 指令和元数据的 ELF 对象。libbpf 解析对象、创建或复用 Map、处理重定位并请求加载程序。
2. 内核 `bpf_prog_load()` 调用验证器入口 `bpf_check()`，沿可能执行的路径跟踪寄存器类型、标量范围、指针来源与栈初始化，检查访问边界和程序复杂度。
3. 通过检查后，程序可由解释器或即时编译（JIT）后的机器码执行，取决于内核配置和架构；还要通过相应接口挂到设备、套接字或跟踪点。**加载成功不代表已有流量经过**。

例如查询 Map 后结果可能为空，需先判断再读取值；直接解析包头时，要先证明访问末端不越过 `data_end`。验证器无法判断业务规则是否符合预期。

## 4. 数据与类型的生命周期

| 对象 | 用途 | 独立约束 |
| --- | --- | --- |
| 数组与散列表 | 固定索引统计或按流查找 | 容量、并发更新和淘汰策略 |
| 每 CPU Map | 减少多核写同一缓存行 | 读取时需汇总，内存随 CPU 数量增长 |
| BPF 类型格式（BTF） | 描述类型与字段布局 | 需要目标类型信息与匹配的重定位 |
| 挂接关系与固定引用 | 使程序或 Map 在加载进程退出后仍可被持有 | 卸载时分别检查挂点、文件描述符和固定路径 |

一次编译、多处运行（CO-RE）由加载器结合目标 BTF 调整字段访问，`bpf_object__relocate_core()` 是随树 libbpf 的入口之一。它不能让目标内核自动具备缺失的 Helper。

### 一个计数程序的三类失败

| 最早发生的阶段 | 应保留的证据 | 可能的修正 |
| --- | --- | --- |
| libbpf 加载准备 | BTF、CO-RE 或 Map 兼容日志 | 校对目标类型信息、映射结构和程序类型 |
| 内核程序加载 | Verifier 日志与被拒指令 | 校对每条控制路径上的指针类型和边界 |
| 挂接与运行 | 接口、方向、挂接模式和 Map ID | 确认收包经过这个挂点，再按键汇总计数 |

若进程退出但挂点或 bpffs 中的固定引用仍在，查询可看到旧程序和旧 Map；替换时应验证加载版本与被挂接版本的 ID。

## 5. 局限

- **能力受挂点与目标内核约束**：Helper、字段、返回值契约都随程序类型和目标内核变化。
- **验证器只证明安全，不证明正确**：业务规则是否符合预期仍需单独验证。
- **引用可能残留**：进程退出不等于卸载，旧程序/Map 可能仍被挂点持有。

## 6. 基础验证

按[第 52 章](../part05-kernel-networking/52-kernel-source-reading.md)进入发布包根目录，只读查找加载与重定位的边界：

```sh
grep -n 'bpf_check(&prog' kernel/bpf/syscall.c
grep -n '^int bpf_check(' kernel/bpf/verifier.c
grep -n '^bpf_object__relocate_core(' tools/lib/bpf/libbpf.c
```

实机可另用 `bpftool prog show` 与 `bpftool net show` 对照已加载程序和网络挂点。**预期结果**为前者的程序未必出现在后者。本实验未运行。

## 7. 本章小结

先确定上下文与返回值契约，再检查加载、验证、挂接和引用。CO-RE 解决类型布局差异，程序能力还取决于目标内核。

## 8. TODO

- [ ] 在目标环境用同一程序对照有无边界检查的加载日志，记录编译器与 BTF 来源。

## 9. 参考资料

- Linux `v6.1.194` · [`kernel/bpf/syscall.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/kernel/bpf/syscall.c?h=v6.1.194#n2510)、[`kernel/bpf/verifier.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/kernel/bpf/verifier.c?h=v6.1.194#n15547)、[`tools/lib/bpf/libbpf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/tools/lib/bpf/libbpf.c?h=v6.1.194#n5666)、[`Documentation/bpf/maps.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/bpf/maps.rst?h=v6.1.194)、[`tools/bpf/bpftool/Documentation/bpftool-net.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/tools/bpf/bpftool/Documentation/bpftool-net.rst?h=v6.1.194)、[`tools/bpf/bpftool/Documentation/bpftool-prog.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/tools/bpf/bpftool/Documentation/bpftool-prog.rst?h=v6.1.194)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](107-remote-networking-labs-and-troubleshooting.md) · [下一章](109-xdp-and-af-xdp.md)
