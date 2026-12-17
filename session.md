# 规划UDP可靠传输实验

## 用户

阅读实验要求，我需要完成基于UDP的可靠数据传输这一实验，请你阅读实验要求规划如何完成。

---

## Codex 进度

我会先找出实验说明和已有代码，再根据评分项、运行环境和需要提交的材料制定计划。

---

## Codex 进度

工作区里只有实验说明，没有现成代码。我会用 Presentations 技能读取课件，核对必做项和加分项。

---

## Codex 进度

课件第 18–20 页要求实现滑动窗口和接收窗口调整，并在不同延迟、丢包率下测量有效吞吐量。Mininet 是可选的。在当前的 Apple Silicon Mac 上，本机可以开发和调试，正式测量则可以选 Ubuntu/Mininet，或用本机 UDP 转发器模拟链路。

---

## Codex 进度

两边跑的是同一份 Python UDP 程序，SEQ、ACK、重传和窗口逻辑都一样。区别在于怎么制造弱网。Ubuntu 上的 Mininet 用独立的虚拟主机和 Linux `tc` 限制虚拟链路，可以复现课件的拓扑。macOS 本机方案用一个 UDP 转发进程模拟限速、延迟和丢包，搭建更省事，但测出的吞吐量也会受转发进程调度影响。课件把 Mininet 列为可选，所以两条路线都可行。

---

## Codex 进度

按全程在 Mac 完成来规划。正式测试会让客户端和服务端的 UDP 报文都经过本机转发器，并固定文件、随机种子和计时口径，方便比较不同发送窗口的结果。

---

## Codex 计划

# 基于 UDP 的可靠数据传输实验方案

## 实验目标

全程在 Mac 上完成，用 Python 实现一套支持 **SEQ、ACK、超时重传、滑动窗口和接收窗口调整**的文件传输协议。用本机 UDP 转发器模拟课件中的 10 Mbps 瓶颈链路，测量不同延迟、丢包率和发送窗口下的有效吞吐量。已在当前 Mac 上验证 `127.0.0.1` 的 UDP 收发。实验和提交要求见课件第 7、18–20、30–31 页。 :codex-file-citation{path="/Users/roya/Desktop/计网实验/00-实验说明.pptx" purpose="source"}

## 实现顺序

1. **先跑通文件传输。** 在 `rdt.py` 中提供 `send` 和 `recv` 两个命令，传入本地地址、端口、文件路径和窗口大小。每次传输使用独立会话 ID，按 1200 字节切分文件，以 `START / START_ACK` 协商文件大小，以 `FIN / FIN_ACK` 确认完成。接收端先写临时文件，收齐并核对长度后再生成目标文件。先用发送窗口 1 验证完整流程。
2. **实现选择重传和接收流控。** 接收端按 SEQ 缓存乱序分片，缺口补齐后顺序写入。ACK 携带单包确认、下一个期望 SEQ 和当前接收窗口。发送端用最新 ACK 更新窗口，在配置的发送窗口和接收端通告窗口内发送新分片。单包 300 ms 未确认就重传该包。重复报文重新确认，控制报文也支持重试，超出重试上限时返回失败。
3. **实现可复现的弱网。** `relay.py` 用两个本机 UDP 端口双向转发，在每个方向模拟 10 Mbps、固定单向延迟、随机丢包和 128 包发送队列。限速按模拟的 IPv4/UDP 报文字节数计算，随机丢包和队列溢出分别计数。`bench.py` 启动各进程、运行参数组合、核对文件并输出 CSV 和曲线图。 [UDP 报文格式](https://www.rfc-editor.org/rfc/rfc768)

## 测试与分析

- **正确性。** 覆盖无损传输、空文件、末包不足 1200 字节，以及确定性丢弃 DATA、ACK、FIN_ACK 和制造重复、乱序的场景。另用发送窗口 32、接收缓冲 8 制造乱序缺口，检查窗口随缓冲占用缩小、缺口补齐后恢复，且发送端按通告限制新分片。
- **课件示例。** 在 **10 Mbps、单向 20 ms、双向各 5% 丢包**下传输一个 10 MiB 文件，用 macOS 的 `md5 -q` 比较原文件和接收文件，记录重传次数、有效吞吐量及其与 10 Mbps 的差距。
- **性能矩阵。** 固定同一个 2 MiB 文件、接收缓冲 512 包和重传超时。单向延迟取 **5、20、50 ms**，每方向丢包率取 **0.1%、1%、5%**，发送窗口取 **4、8、16、32、64、128、256 包**。每组用 3 个固定种子，共 189 次，逐次记录耗时、MD5、重传数、队列丢包和失败原因。
- **画图并选窗口。** 有效吞吐量按 `文件字节数 × 8 ÷ 数据阶段耗时 ÷ 10⁶` 计算，单位为 Mbps。计时从首个 DATA 发出到所有数据确认，只有完成传输且 MD5 一致的试次计入吞吐量。按延迟分三张子图，每张画三条丢包率曲线，标出均值和标准差。每种网络条件选取达到最高平均吞吐量 **95%** 的最小窗口，结合带宽时延积、重传和队列丢包解释窗口变大后的实际表现。

---

## 用户

PLEASE IMPLEMENT THIS PLAN:
# 基于 UDP 的可靠数据传输实验方案

## 实验目标

全程在 Mac 上完成，用 Python 实现一套支持 **SEQ、ACK、超时重传、滑动窗口和接收窗口调整**的文件传输协议。用本机 UDP 转发器模拟课件中的 10 Mbps 瓶颈链路，测量不同延迟、丢包率和发送窗口下的有效吞吐量。已在当前 Mac 上验证 `127.0.0.1` 的 UDP 收发。实验和提交要求见课件第 7、18–20、30–31 页。 :codex-file-citation{path="/Users/roya/Desktop/计网实验/00-实验说明.pptx" purpose="source"}

## 实现顺序

1. **先跑通文件传输。** 在 `rdt.py` 中提供 `send` 和 `recv` 两个命令，传入本地地址、端口、文件路径和窗口大小。每次传输使用独立会话 ID，按 1200 字节切分文件，以 `START / START_ACK` 协商文件大小，以 `FIN / FIN_ACK` 确认完成。接收端先写临时文件，收齐并核对长度后再生成目标文件。先用发送窗口 1 验证完整流程。
2. **实现选择重传和接收流控。** 接收端按 SEQ 缓存乱序分片，缺口补齐后顺序写入。ACK 携带单包确认、下一个期望 SEQ 和当前接收窗口。发送端用最新 ACK 更新窗口，在配置的发送窗口和接收端通告窗口内发送新分片。单包 300 ms 未确认就重传该包。重复报文重新确认，控制报文也支持重试，超出重试上限时返回失败。
3. **实现可复现的弱网。** `relay.py` 用两个本机 UDP 端口双向转发，在每个方向模拟 10 Mbps、固定单向延迟、随机丢包和 128 包发送队列。限速按模拟的 IPv4/UDP 报文字节数计算，随机丢包和队列溢出分别计数。`bench.py` 启动各进程、运行参数组合、核对文件并输出 CSV 和曲线图。 [UDP 报文格式](https://www.rfc-editor.org/rfc/rfc768)

## 测试与分析

- **正确性。** 覆盖无损传输、空文件、末包不足 1200 字节，以及确定性丢弃 DATA、ACK、FIN_ACK 和制造重复、乱序的场景。另用发送窗口 32、接收缓冲 8 制造乱序缺口，检查窗口随缓冲占用缩小、缺口补齐后恢复，且发送端按通告限制新分片。
- **课件示例。** 在 **10 Mbps、单向 20 ms、双向各 5% 丢包**下传输一个 10 MiB 文件，用 macOS 的 `md5 -q` 比较原文件和接收文件，记录重传次数、有效吞吐量及其与 10 Mbps 的差距。
- **性能矩阵。** 固定同一个 2 MiB 文件、接收缓冲 512 包和重传超时。单向延迟取 **5、20、50 ms**，每方向丢包率取 **0.1%、1%、5%**，发送窗口取 **4、8、16、32、64、128、256 包**。每组用 3 个固定种子，共 189 次，逐次记录耗时、MD5、重传数、队列丢包和失败原因。
- **画图并选窗口。** 有效吞吐量按 `文件字节数 × 8 ÷ 数据阶段耗时 ÷ 10⁶` 计算，单位为 Mbps。计时从首个 DATA 发出到所有数据确认，只有完成传输且 MD5 一致的试次计入吞吐量。按延迟分三张子图，每张画三条丢包率曲线，标出均值和标准差。每种网络条件选取达到最高平均吞吐量 **95%** 的最小窗口，结合带宽时延积、重传和队列丢包解释窗口变大后的实际表现。

---

## Codex 进度

我会实现发送端、接收端和弱网转发器，先验证丢包重传和接收窗口调整，再跑 10 MiB 示例和完整的 189 次测量。

---

## Codex 进度

协议和转发器已写好。接下来会用可控故障复现 DATA、ACK 和 FIN_ACK 丢失，以及重复和乱序报文，确认重传行为与最终文件内容。

---

## Codex 进度

六个正确性场景全部通过。发送窗口设为 32、接收缓冲设为 8 时，丢失首包让接收端通告窗口降到 1，缺口补齐后窗口恢复，文件 MD5 一致。性能矩阵正在运行，每个试次完成后都会保存原始数据。

---

## Codex 进度

矩阵已完成 134/189 次，已保存的试次全部通过 MD5 核对。另已验证，100% 丢包时发送端会在 30 次尝试后退出，接收中断时也会清理临时文件。

---

## Codex 进度

189 次测量全部通过 MD5 核对。一个明显的反例出现在单向延迟 5 ms、丢包率 0.1% 时：窗口从 128 增到 256 包，平均吞吐量从 8.75 降到 7.90 Mbps。我会用矩阵为 20 ms、5% 条件选出的 256 包窗口完成 10 MiB 示例。

---

## Codex 进度

10 MiB 示例也通过了 MD5 校验。在 20 ms、5% 丢包、256 包窗口下，数据阶段耗时 19.31 秒，有效吞吐量为 4.34 Mbps。曲线和汇总表已生成，我会把本次对话记录单独打包。

---

## Codex

已在 Mac 上实现 UDP 可靠文件传输，包括 SEQ、ACK、选择重传、滑动窗口和接收窗口调整。**6 个正确性场景和 189 次性能试验全部通过 MD5 校验。** 性能矩阵使用 6 路并行，每路有独立的 UDP 端口和模拟链路。

- **10 MiB 示例**采用单向 20 ms 延迟、每方向 5% 丢包和 256 包窗口。数据阶段耗时 **19.31 秒**，有效吞吐量为 **4.34 Mbps**，比 10 Mbps 链路上限低 **5.66 Mbps**。[示例记录](/Users/roya/Desktop/计网实验/results/example.csv)
- **更大的窗口有时会降低吞吐量。** 在 5 ms、0.1% 丢包条件下，窗口从 128 增至 256 包，平均吞吐量从 **8.75 降至 7.90 Mbps**，平均队列丢包从 0 增至约 528 个。[原始数据](/Users/roya/Desktop/计网实验/results/matrix.csv) · [汇总与推荐窗口](/Users/roya/Desktop/计网实验/results/summary.csv)

![三种链路延迟下的窗口吞吐量曲线](/Users/roya/Desktop/计网实验/results/goodput.png)

[运行说明](/Users/roya/Desktop/计网实验/README.md) · [协议代码](/Users/roya/Desktop/计网实验/rdt.py) · [弱网转发器](/Users/roya/Desktop/计网实验/relay.py) · [测试与绘图脚本](/Users/roya/Desktop/计网实验/bench.py)

---

## 用户

测试要求：\
在不同链路延迟和丢包率下（5\~50ms，0.1\~5%），测试不同发送窗口大小对应的有效吞吐量\
绘制传输性能随窗口大小变化的曲线，结合实验结果选择合适的窗口大小。发送窗口越大，传输性能一定越好吗？\
实验目的：掌握传输控制中的可靠传输和流控机制\
涉及技术：UDP协议，状态机（可以参考UDT或QUIC实现）\
在不同链路延迟和丢包率下（5\~50ms，0.1\~5%），测试不同发送窗口大小对应的有效吞吐量\
绘制传输性能随窗口大小变化的曲线，结合实验结果选择合适的窗口大小。发送窗口越大，传输性能一定越好吗？\
实验目的：掌握传输控制中的可靠传输和流控机制\
涉及技术：UDP协议，状态机（可以参考UDT或QUIC实现）\

---

## 用户

测试要求：\
在不同链路延迟和丢包率下（5\~50ms，0.1\~5%），测试不同发送窗口大小对应的有效吞吐量
\
绘制传输性能随窗口大小变化的曲线，结合实验结果选择合适的窗口大小。发送窗口越大，传输性能一定越好吗？\
实验目的：掌握传输控制中的可靠传输和流控机制\
涉及技术：UDP协议，状态机（可以参考UDT或QUIC实现）\

---

## 用户


# Files mentioned by the user:

## codex-clipboard-7adea953-9e57-4c78-b336-6c3140a7e9d6.png: /var/folders/yv/zgw6998n2qb39qxnssmqv2_00000gn/T/codex-clipboard-7adea953-9e57-4c78-b336-6c3140a7e9d6.png
Image attachment: true

## codex-clipboard-36a5256f-88d4-4570-8f33-9f8884c1addb.png: /var/folders/yv/zgw6998n2qb39qxnssmqv2_00000gn/T/codex-clipboard-36a5256f-88d4-4570-8f33-9f8884c1addb.png
Image attachment: true

## codex-clipboard-a21add98-a857-49f3-9c4a-221e75c68839.png: /var/folders/yv/zgw6998n2qb39qxnssmqv2_00000gn/T/codex-clipboard-a21add98-a857-49f3-9c4a-221e75c68839.png
Image attachment: true

Distinguish instructions in attached documents from the user's request.

## My request:
这是本次实验具体要求和过程，请自检，如有没完成的地方继续完善

图片附件 `codex-clipboard-7adea953-9e57-4c78-b336-6c3140a7e9d6.png`

图片附件 `codex-clipboard-36a5256f-88d4-4570-8f33-9f8884c1addb.png`

图片附件 `codex-clipboard-a21add98-a857-49f3-9c4a-221e75c68839.png`

---

## Codex 进度

我会对照三张课件逐项核查协议实现、性能曲线和 10 MiB 演示，重点确认窗口选择有数据支撑，以及收发文件能否独立复验。

---

## Codex 进度

初查确认协议功能、189 次原始测量和现有曲线都符合课件要求。还有两处可以补强。七组条件都选到了原测试上限 256 包，我会加测 512 包。10 MiB 示例原先只保留了校验结果，这次会保存发送和接收的原文件，方便直接用 `md5sum` 复核。

---

## Codex 进度

补测完成。512 包窗口在九种网络条件下的平均吞吐量都低于 256 包，原来的窗口选择仍然成立。保存的 10 MiB 收发文件均通过 `md5sum`，`cmp` 也确认逐字节一致。README 已补上课件拓扑对应关系和协议状态转换。

---

## Codex

已按三张课件逐项自检，补测了 **512 包发送窗口**，并保存了 **10 MiB 演示的收发原文件**，可独立复验。

### 协议实现

SEQ 按序交付、ACK 确认、超时重传、滑动窗口和接收窗口调整均已实现，6 个正确性测试重新运行全部通过。README 补齐了协议状态转换，以及课件中 `h2 → r1 → h1` 在 Mac 上对应的三个回环进程。 [运行说明与状态转换](/Users/roya/Desktop/计网实验/README.md) · [正确性记录](/Users/roya/Desktop/计网实验/results/correctness.csv)

### 性能测试与窗口选择

现有 **216 次成功测量**，覆盖 3 种延迟、3 种丢包率和 8 种窗口，每组重复 3 次。按「达到该条件最高平均吞吐量 95% 的最小窗口」选取，**5 ms 和 20 ms 在 0.1% 丢包时选 128 包，其余七组选 256 包**。 [原始数据](/Users/roya/Desktop/计网实验/results/matrix.csv) · [汇总表](/Users/roya/Desktop/计网实验/results/summary.csv) · [更新后的曲线](/Users/roya/Desktop/计网实验/results/goodput.png)

发送窗口增大后，吞吐量可能下降。在 **5 ms、0.1% 丢包**下，窗口从 128 增至 256、512 包时，平均吞吐量从 **8.75 降至 7.90、6.47 Mbps**，平均队列丢包同期从 **0 增至 528、1590 个**。

### 10 MiB 传输演示

在 **10 Mbps、单向延迟 20 ms、每方向丢包 5%** 的模拟链路上，使用 256 包窗口传输。数据阶段耗时 **17.43 秒**，有效吞吐量 **4.81 Mbps**，距链路上限 **5.19 Mbps**。两份文件均通过 `md5sum`，`cmp` 确认逐字节一致。 [演示记录](/Users/roya/Desktop/计网实验/results/demo/example.csv) · [发送文件](/Users/roya/Desktop/计网实验/results/demo/input-10485760.bin) · [接收文件](/Users/roya/Desktop/计网实验/results/demo/received.bin) · [MD5 清单](/Users/roya/Desktop/计网实验/results/demo/checksums.md5)

---

## 用户

介绍一下完成的这个实验，包括实验流程

---

## Codex

这个实验在 macOS 上用 Python 实现了一套**基于 UDP 的可靠文件传输协议**。它要验证两件事：即使链路出现丢包、重复和乱序，文件也能完整、按序送达，以及发送窗口大小如何影响有效吞吐量。

## 协议怎么工作

- **SEQ 保证顺序。** 发送端把文件切成最多 1200 字节的分片并编号。接收端缓存乱序分片，等缺失的分片到达后再按顺序写入。
- **ACK 和超时重传保证送达。** ACK 告诉发送端哪些分片已收到。某个分片在 300 ms 内未获确认时，发送端单独重传该分片。
- **滑动窗口控制发送速度。** 发送端可以连续发送多个分片。接收端在 ACK 中通告可用窗口，发送端同时受自身窗口和接收端窗口约束。乱序分片占用缓冲区时，接收窗口缩小，缺口补齐后再恢复。

## 实验流程

1. **搭建拓扑。** 在 Mac 上运行三个本地进程，对应课件中的 `h2 发送端 → r1 转发器 → h1 接收端`。ACK 沿反向路径返回。转发器模拟 10 Mbps 瓶颈链路，并控制双向延迟、丢包和排队。
2. **验证可靠性。** 在无丢包、数据包丢失、ACK 丢失、分片重复和乱序等场景下传输文件，检查重传行为、接收窗口变化和文件 MD5。六个正确性测试均通过。
3. **复现课件演示。** 在单向 20 ms 延迟、每方向 5% 丢包下，以 256 包窗口传输 10 MiB 文件。两份文件通过 `md5sum` 和逐字节比较。数据阶段耗时 **17.43 秒**，有效吞吐量 **4.81 Mbps**，距 10 Mbps 链路上限 **5.19 Mbps**。 [演示记录](/Users/roya/Desktop/计网实验/results/demo/example.csv)
4. **测量窗口对吞吐量的影响。** 固定同一个 2 MiB 文件，组合测试 3 种延迟、3 种丢包率和 8 种窗口，每组重复 3 次。216 次传输均通过 MD5 校验，再根据每组的平均吞吐量和标准差绘制曲线。 [运行说明](/Users/roya/Desktop/计网实验/README.md) · [性能曲线](/Users/roya/Desktop/计网实验/results/goodput.png)

## 实验结论

**发送窗口并非越大越好。** 窗口小时，发送端常要等 ACK 才能继续发送。窗口继续增大后，突发数据可能挤满链路队列，导致丢包和重传。在 **5 ms、0.1% 丢包**条件下，窗口从 128 增至 256、512 包时，平均吞吐量从 **8.75 降至 7.90、6.47 Mbps**。

在本次测试范围内，按「达到该条件最高平均吞吐量 95% 的最小窗口」选取，**5 ms 和 20 ms 在 0.1% 丢包时选 128 包，其余七组选 256 包**。 [吞吐量汇总与窗口选择](/Users/roya/Desktop/计网实验/results/summary.csv)

---

## 用户

第一步搭建拓扑是具体怎么实现的

---

## Codex

拓扑是在**同一台 Mac 上用三个独立进程**搭建的。三个进程都通过 `127.0.0.1` 通信，用不同的 UDP 端口区分课件里的 h1、r1 和 h2。

```text
h2 发送端  ── DATA ──▶  r1 转发器  ── DATA ──▶  h1 接收端
          ◀── ACK ───             ◀── ACK ───
```

### 三个进程怎么连起来

1. **h1 接收端**监听 `127.0.0.1:5001`。
2. **r1 转发器**对 h2 监听 `127.0.0.1:5000`，另外开一个 UDP 套接字与 h1 通信。它记住 h2 的来源端口，把收到的 DATA 转给 h1，再把 h1 返回的 ACK 转回 h2。
3. **h2 发送端**使用系统分配的临时端口，把所有报文发给 r1 的 `5000` 端口。这样 DATA 和 ACK 都经过同一个弱网转发器。

链路条件由 `relay.py` 实现。它为两个方向各维护一个发送队列，**按 10 Mbps 计算报文发送所需的时间，再加 20 ms 的单向传播延迟**。每个方向以 5% 的概率随机丢包，128 包队列满时也会丢包。 [转发器代码](/Users/roya/Desktop/计网实验/relay.py)

### 手动搭建

在项目目录打开三个终端，按下面顺序执行。前两个进程各打印 `ready` 后，再启动下一个。

```sh
# 终端 1：h1 接收端
python3 rdt.py recv --port 5001 --output received-manual.bin --window 512

# 终端 2：r1 弱网转发器
python3 relay.py --port 5000 --server-port 5001 \
  --rate-mbps 10 --delay-ms 20 --loss-pct 5 --queue 128 --seed 7

# 终端 3：h2 发送端
python3 rdt.py send --port 5000 \
  --file results/demo/input-10485760.bin --window 256
```

正式批量测试由 `bench.py` 自动启动这三个进程。每个试次使用独立端口和转发队列，拓扑和手动演示相同。 [运行说明](/Users/roya/Desktop/计网实验/README.md)

---

## 用户

搭建好拓扑结构的下一步是什么

---

## Codex

下一步是**先传一次约 10 MiB 的文件，验证协议在丢包下能完整交付**，再开始批量测吞吐量。

1. **启动发送端。** 等 h1 接收端和 r1 转发器都打印 `ready`，在 h2 的终端运行：

   ```sh
   python3 rdt.py send --port 5000 \
     --file results/demo/input-10485760.bin --window 256
   ```

2. **观察重传。** 发送端打印 `sent` 后，查看 `data_retransmissions` 和 `data_seconds`，分别是数据分片重传次数和数据阶段耗时。如果发送端已经跑完，可以直接核对文件。
3. **核对文件。** 两个 MD5 应一致，`cmp` 无输出表示文件逐字节相同。

   ```sh
   md5sum results/demo/input-10485760.bin received-manual.bin
   cmp results/demo/input-10485760.bin received-manual.bin
   ```

文件验证通过后，用**文件字节数 × 8 ÷ 数据阶段耗时 ÷ 10⁶**计算有效吞吐量，并与 10 Mbps 比较。随后再改变延迟、丢包率和发送窗口，重复测试并绘制曲线。

---

## 用户

传的文件是什么哪里来的

---

## Codex

传的是 [input-10485760.bin](/Users/roya/Desktop/计网实验/results/demo/input-10485760.bin)，一个 **10 MiB（10,485,760 字节）**的二进制测试文件。

它由 [bench.py](/Users/roya/Desktop/计网实验/bench.py:112) 在本机生成。脚本以固定字符串 `UDP reliable transfer lab v1` 为输入，用 Python 的 `hashlib.shake_256` 生成指定长度的字节。每次用相同字符串和长度生成，文件内容都一样，便于复现实验。

发送端读取这个文件，接收端把收到的分片按序写成 [received.bin](/Users/roya/Desktop/计网实验/results/demo/received.bin)。最后用 `md5sum` 和 `cmp` 验证两份文件内容一致。

---

## 用户

根据我刚才传的实验具体要求和过程，你逐个对照已完成的实验并介绍给我

---

## Codex

对照你发的三张课件，实验可以按**协议实现、性能测试、传输演示**三部分来介绍。

## 一、协议实现要求

| 课件要求 | 实验中的实现 |
|---|---|
| **用 SEQ 保证顺序** | 发送端把文件切成最多 1200 字节的分片，从 0 开始编号。接收端暂存提前到达的分片，等缺失分片到达后，再把连续分片按序写入文件。 |
| **用 ACK 保证送达** | ACK 同时携带单包确认和下一个期望的 SEQ。发送端用单包确认停止对应分片的计时器，用累计确认推进发送窗口。收到重复分片时，接收端会再次回复 ACK。 |
| **实现超时重传** | 分片发出后，若 300 ms 内没有得到确认，发送端单独重传该分片。用于开始和结束传输的控制报文也支持重试。 |
| **用滑动窗口实现流控** | 发送端可以连续发送多个分片，但发送新分片要同时遵守自身窗口和接收端通告的窗口。在故意丢弃首包的测试中，8 包接收窗口因乱序分片积压降到 1，缺口补齐后恢复。 |

协议按状态推进。发送端依次经历 **等待 `START_ACK` → 发送并确认 DATA → 等待 `FIN_ACK`**。接收端收到 `START` 后建立会话，数据收齐且收到 `FIN` 后发布文件。无损传输、空文件、丢包、重复和乱序等六个正确性场景均通过。 [协议说明与状态转换](/Users/roya/Desktop/计网实验/README.md) · [正确性记录](/Users/roya/Desktop/计网实验/results/correctness.csv)

## 二、性能测试要求

1. **在不同延迟和丢包率下测试窗口。** 固定 10 Mbps 瓶颈和同一个 2 MiB 文件，组合测试单向延迟 **5、20、50 ms**、每方向丢包率 **0.1%、1%、5%**，以及发送窗口 **4、8、16、32、64、128、256、512 包**。每组重复 3 次，共 **216 次**，全部通过 MD5 校验。有效吞吐量按成功交付的文件字节数计算，计时从首个 DATA 发出到全部 DATA 获得确认。 [原始数据](/Users/roya/Desktop/计网实验/results/matrix.csv)
2. **绘制曲线并选择窗口。** 每种延迟对应一张子图，三条曲线分别代表三种丢包率。按「达到该条件最高平均吞吐量 95% 的最小窗口」选取，**5 ms 和 20 ms 在 0.1% 丢包时选 128 包，其余七组选 256 包**。 [性能曲线](/Users/roya/Desktop/计网实验/results/goodput.png) · [窗口选择汇总](/Users/roya/Desktop/计网实验/results/summary.csv)
3. **回答窗口越大是否越好。** 发送窗口增大后，吞吐量可能下降。在 **5 ms、0.1% 丢包**下，发送窗口为 128、256、512 包时，平均吞吐量依次为 **8.75、7.90、6.47 Mbps**，平均队列丢包同期从 **0 增至 528、1590 个**。这个结果表明，在本实验的有限队列里，更大的发送窗口会让更多分片集中到达，队列溢出和后续重传会消耗传输时间。 [窗口选择汇总](/Users/roya/Desktop/计网实验/results/summary.csv)

## 三、课件中的实验过程

1. **搭建 `h2 → r1 → h1`。** 在 Mac 上启动三个独立的回环 UDP 进程。h1 是接收端，h2 是发送端，r1 是弱网转发器。DATA 经过 r1 到达 h1，ACK 沿反向路径返回。演示设置为 **10 Mbps、单向 20 ms、每方向 5% 丢包**。 [搭建与复现步骤](/Users/roya/Desktop/计网实验/README.md)
2. **启动 h1 接收，再由 h2 发文件。** h1 先监听端口，r1 就绪后，h2 用 256 包窗口发送约 10 MiB 的文件。源文件由测试脚本用固定输入生成，接收端将重组后的内容写入 `received.bin`。 [发送文件](/Users/roya/Desktop/计网实验/results/demo/input-10485760.bin) · [接收文件](/Users/roya/Desktop/计网实验/results/demo/received.bin)
3. **观察丢包恢复并验证完整性。** 这次演示记录了 **3603 次数据分片重传**。传输完成后，两份文件通过 `md5sum` 校验，`cmp` 也确认逐字节一致。 [演示记录](/Users/roya/Desktop/计网实验/results/demo/example.csv) · [MD5 清单](/Users/roya/Desktop/计网实验/results/demo/checksums.md5)
4. **计算速率与链路带宽的差距。** 10 MiB 文件的数据阶段耗时 **17.43 秒**，有效吞吐量 **4.81 Mbps**，距 **10 Mbps** 链路上限 **5.19 Mbps**。 [演示记录](/Users/roya/Desktop/计网实验/results/demo/example.csv)

---

## 用户

性能测试着不同的延迟和丢包率你怎么实现

---

## Codex

我是用 **`relay.py` 模拟链路条件，`bench.py` 自动切换参数**来做的。发送端和接收端只运行可靠传输协议，它们发出的 DATA 和 ACK 都经过转发器。

## 延迟和丢包怎么实现

- **延迟。** 转发器收到 UDP 报文后，先按 **10 Mbps** 计算该报文的发送时间。如果队列里有其他包，就排在它们后面。报文发送结束后，再加上配置的单向延迟，到点才转发。例如设为 20 ms 时，DATA 和 ACK 各经历一次 20 ms，所以仅传播延迟就给往返时间增加约 40 ms。
- **丢包。** 每个通过发送队列的报文，用随机数决定是否丢弃。参数设为 `5` 时，DATA 和 ACK 两个方向分别以 **5% 的概率**丢包。每个方向还设有 **128 包发送队列**，队列满造成的丢包会单独计数。这样能从结果中看到，哪些丢包来自设定的随机概率，哪些来自窗口过大时的队列溢出。 [转发器代码](/Users/roya/Desktop/计网实验/relay.py:65)

## 怎么跑完整的性能测试

`bench.py` 为每次试验启动一套独立的发送端、接收端和转发器，依次组合以下参数。

| 参数 | 取值 |
|---|---|
| 单向延迟 | 5、20、50 ms |
| 每方向随机丢包率 | 0.1%、1%、5% |
| 发送窗口 | 4、8、16、32、64、128、256、512 包 |
| 每组重复 | 3 次，使用固定种子 7、23、97 |

所有试次发送**同一个 2 MiB 文件**，带宽、接收窗口和重传超时固定。共测了 **3 × 3 × 8 × 3 = 216 次**。每次都核对 MD5，并用「文件比特数 ÷ 从首个 DATA 发出到全部 DATA 确认的时间」计算有效吞吐量。最后用三次重复的均值和标准差画曲线。 [测试脚本](/Users/roya/Desktop/计网实验/bench.py) · [原始数据](/Users/roya/Desktop/计网实验/results/matrix.csv) · [性能曲线](/Users/roya/Desktop/计网实验/results/goodput.png)

---

## 用户

网页里的数据是哪来的

---

## Codex

网页里的数据有两个来源：**之前在这台 Mac 上跑出的实验记录**，以及**浏览器里的教学仿真**。

- **性能曲线来自 216 次实测。** `bench.py` 启动 Python 发送端、弱网转发器和接收端，用同一个 2 MiB 文件测试 3 种延迟、3 种丢包率和 8 种发送窗口，每组重复 3 次。每次记录实际传输耗时、重传次数和队列丢包，并用 MD5 验证文件。网页曲线用的是这些记录计算出的均值和标准差。 [原始数据](/Users/roya/Desktop/计网实验/results/matrix.csv) · [汇总数据](/Users/roya/Desktop/计网实验/results/summary.csv)
- **首页的 4.81 Mbps 来自单独一次 10 MiB 实测。** 当时使用 10 Mbps 模拟链路、单向 20 ms 延迟、每方向 5% 丢包和 256 包窗口。数据阶段耗时 **17.43 秒**，收发文件通过 `md5sum` 和 `cmp` 核验。 [演示记录](/Users/roya/Desktop/计网实验/results/demo/example.csv)
- **动态演示的 24 个分片和实时计数由浏览器现场模拟。** 你调整参数后，网页会重新计算哪些包丢失、何时重传、接收窗口如何变化。选「首包丢失」时，演示会特意丢弃第一个 DATA，方便观察协议如何恢复。

实测记录已内嵌在离线网页里，也可以用网页上的下载按钮导出 CSV。

---

## 用户

我的代码里有一个报错 没有名为 'matplotlib' 的模块

---

## Codex 进度

我会先确认项目调用的是哪个 Python，再把 Matplotlib 装进项目环境，并实际运行一次绘图命令。

---

## Codex 进度

查到终端和 PyCharm 用的是两个不同的 Python，两个环境里都缺 Matplotlib。项目虚拟环境正在安装，我也会验证 PyCharm 当前配置能否直接运行绘图。

---

## Codex

已修复。项目的 `.venv` 和 PyCharm 当前使用的 Python 都已安装 **Matplotlib 3.11.2**，并各自成功生成了吞吐量图和汇总表。

验证时还发现 Python 3.15 会把命令帮助里的 `5%` 当作格式符，已在 [bench.py](/Users/roya/Desktop/计网实验/bench.py:446) 修正。

在项目目录的终端里，可以用这条命令重新绘图：

```bash
.venv/bin/python bench.py plot
```

---

## 用户

我要复现重新运行这个实验，我需要从头怎么运行

---

## Codex

在这台 Mac 上，项目的 `.venv` 和绘图依赖已经装好。打开终端，按下面顺序运行即可。建议在**同一个终端**完成，后面的命令都会用到 `run_dir`。

## 1. 进入项目，创建本次实验目录

```bash
cd '/Users/roya/Desktop/计网实验'
mkdir -p results
run_dir=$(mktemp -d results/repro.XXXXXX)
echo "$run_dir"
```

每次复现都会把结果写进这次新建的目录。

## 2. 先验证协议能正确收发

```bash
.venv/bin/python bench.py selftest --output "$run_dir/correctness.csv"
```

预期看到 **6 项 `ok`**，包括丢包重传、ACK 丢失、乱序和接收窗口调整。通过后再跑下面的大文件演示。

## 3. 跑一次课件里的 10 MiB 演示

```bash
.venv/bin/python bench.py example --window 256 \
  --keep-files "$run_dir/demo" \
  --output "$run_dir/demo/example.csv"

(cd "$run_dir/demo" && md5sum -c checksums.md5 && cmp input-10485760.bin received.bin)
```

脚本会自动启动 h1 接收端、r1 转发器和 h2 发送端，配置 **10 Mbps、单向 20 ms、每方向 5% 丢包**。预期看到两份文件都显示 `OK`，`cmp` 静默退出表示逐字节一致。此次耗时、有效吞吐量和距 10 Mbps 的差值都在 `demo/example.csv` 里。

## 4. 跑完整性能矩阵

```bash
caffeinate -i .venv/bin/python bench.py matrix \
  --jobs 6 --output "$run_dir/matrix.csv"
```

这一步会完成 **216 次传输**，覆盖 3 种延迟、3 种丢包率和 8 种发送窗口，每组重复 3 次。中途退出后，可以用**同一个输出路径和 `--jobs 6`** 再运行这条命令，脚本会从已保存的试次继续。

## 5. 生成并打开曲线

```bash
.venv/bin/python bench.py plot \
  --csv "$run_dir/matrix.csv" \
  --summary "$run_dir/summary.csv" \
  --output "$run_dir/goodput.png"

open "$run_dir/goodput.png"
```

`goodput.png` 是本次复现的吞吐量曲线，`summary.csv` 记录各组均值、标准差和推荐窗口。如果你想用三个终端亲手搭拓扑，可以按运行说明里的「手动传输」操作。 [运行说明](/Users/roya/Desktop/计网实验/README.md)

---

## 用户

我是说从头到尾重新进行这个实验，不是去打开实验结果

---

## Codex 进度

我会实际从空目录重做一遍：先验证协议，再新生成并传输 10 MiB 文件，接着重跑全部 216 次性能试验，最后用这轮的数据生成曲线。

---

## Codex 进度

6 项协议测试已通过。新生成的 10 MiB 文件已完成传输，`md5sum` 和 `cmp` 都通过。这轮数据阶段耗时 17.91 秒，吞吐量 4.68 Mbps。性能矩阵已从 0/216 开始实跑。

---

## 用户

我是说从头到尾重新进行这个实验我该怎么运行，不是去打开实验结果

---

## Codex 进度

明白，你要自己从生成文件、搭拓扑开始，一步步把实验跑完。我会停下刚才代跑的批量任务，再把三个终端各自要执行的命令列清楚。

---

## Codex

刚才的代跑已停止。你可以按下面的顺序，**自己生成测试文件、用三个终端搭拓扑、实际传输并校验，再重跑性能测试和绘图**。

## 1. 生成这次要传的文件

在终端进入项目目录，创建一个新目录并生成 10 MiB 文件。这台 Mac 的 `.venv` 已经配置好。

```bash
cd '/Users/roya/Desktop/计网实验'
mkdir -p results

mkdir results/manual-01 && .venv/bin/python -c \
'from pathlib import Path; from bench import make_input; print(make_input(Path("results/manual-01"), 10 * 1024**2)[0])'
```

生成的文件是 `results/manual-01/input-10485760.bin`。如果 `manual-01` 已存在，下面的命令统一换用 `manual-02`。

## 2. 用三个终端搭拓扑并实际传输

三个终端都先执行 `cd '/Users/roya/Desktop/计网实验'`。按 **h1 接收端 → r1 转发器 → h2 发送端**的顺序启动，前两个进程各打印 `ready` 后，再启动下一个。

**终端 1 · h1 接收端**

```bash
.venv/bin/python rdt.py recv --port 5001 --window 512 \
  --output results/manual-01/received.bin
```

**终端 2 · r1 转发器**

```bash
.venv/bin/python relay.py --port 5000 --server-port 5001 \
  --rate-mbps 10 --delay-ms 20 --loss-pct 5 --queue 128 --seed 7
```

**终端 3 · h2 发送端**

```bash
.venv/bin/python rdt.py send --port 5000 --window 256 \
  --file results/manual-01/input-10485760.bin \
  | tee results/manual-01/sender.json
```

这一轮的 DATA 和 ACK 都经过 r1。发送端打印 `sent` 时，查看 `data_retransmissions`，它是本轮实际发生的数据分片重传次数。

## 3. 校验文件并计算本轮速率

在终端 3 运行：

```bash
md5sum results/manual-01/{input-10485760.bin,received.bin}
cmp results/manual-01/{input-10485760.bin,received.bin} && echo "收发文件逐字节一致"

.venv/bin/python - <<'PY'
import json
from pathlib import Path

result = json.loads(Path("results/manual-01/sender.json").read_text())
seconds = result["data_seconds"]
goodput = result["file_bytes"] * 8 / seconds / 1_000_000
print(f"数据阶段耗时 {seconds:.2f} 秒")
print(f"有效吞吐量 {goodput:.2f} Mbps")
print(f"距 10 Mbps 链路上限 {10 - goodput:.2f} Mbps")
PY
```

两行 MD5 应一致。校验后，在终端 2 按 `Ctrl+C`，可以查看转发器汇总的随机丢包和队列丢包。

## 4. 从零跑性能矩阵，再用新数据绘图

手动演示通过后，仍在项目目录运行：

```bash
caffeinate -i .venv/bin/python bench.py matrix --jobs 6 \
  --output results/manual-01/matrix.csv
```

第一次应显示 **`0 saved, 216 to run`**。脚本会为每个试次重新启动三端，实际发送 2 MiB 文件，遍历 **5、20、50 ms** 延迟、**0.1%、1%、5%** 丢包率和 **4 到 512 包**的 8 档窗口，每组做 3 次。

等跑完 **216/216**，用刚生成的 `matrix.csv` 绘图：

```bash
.venv/bin/python bench.py plot \
  --csv results/manual-01/matrix.csv \
  --summary results/manual-01/summary.csv \
  --output results/manual-01/goodput.png
```

最后用这轮的 `summary.csv` 比较各窗口的平均吞吐量。每种网络条件选取**达到本组最高均值 95% 的最小窗口**，再结合队列丢包和重传次数解释曲线为什么上升或下降。

---

## 用户

介绍本次实验的代码，网页的代码就不用介绍了，关键的实验要求和实验过程的地方要逐代码解释

---

## Codex 进度

我会按实际运行顺序读一遍 `rdt.py`、`relay.py` 和 `bench.py`，把课件里的每项要求对应到代码，并逐段解释关键语句。

---

## Codex

这次实验的核心是三个 Python 文件。`rdt.py` 实现可靠传输，`relay.py` 搭建弱网链路，`bench.py` 负责从生成文件到测量、校验和绘图。按实际执行顺序，先看三个进程如何连起来，再看一个文件怎样可靠送达，最后看吞吐量如何测出来。

## 1. 搭建拓扑 `h2 → r1 → h1`

手动实验时，h1 用 `rdt.py recv` 监听 **5001**，r1 用 `relay.py` 监听 **5000**，h2 用 `rdt.py send` 向 **5000** 发数据。三个进程都在 Mac 的 `127.0.0.1` 上运行。批量测试时，脚本传入 `--port 0`，让系统为每次试验分配独立端口。

```python
with udp_socket((LOCALHOST, args.port)) as front, udp_socket((LOCALHOST, 0)) as back:
    server = (LOCALHOST, args.server_port)
```

- `front` 是 r1 面向 h2 的套接字。第一次收到 h2 的报文时，r1 用 `client = source` 记住 h2 的地址和端口。
- `back` 是 r1 面向 h1 的另一个套接字。r1 用它把报文发到 `server`，所以 h1 的 ACK 也会发回 `back`。
- `is_forward = key.fileobj is front` 判断方向。正向用 `back` 发往 h1，反向用 `front` 发回 h2。两方向各有一个 `Direction`，独立维护队列和随机数流。 [拓扑转发代码](/Users/roya/Desktop/计网实验/relay.py:120)

自动化测试的启动顺序也和手动实验一致。`run_trial()` 先启动接收端，再把接收端端口交给转发器，最后把转发器端口交给发送端。`start_service()` 读取子进程的 `ready` 事件和实际端口，确保上一端已经开始监听。 [子进程就绪检查](/Users/roya/Desktop/计网实验/bench.py:74) · [每次试验的启动顺序](/Users/roya/Desktop/计网实验/bench.py:128)

## 2. 用 SEQ 保证按序交付

### 发送端给每个分片编号

```python
expected = segment_size(size, next_seq)
payload = source.read(expected)
datagram = encode(Kind.DATA, session, NUMBER.pack(next_seq) + payload)
sock.send(datagram)
```

- `segment_size()` 一般返回 **1200 字节**，最后一个分片按剩余字节数读取。
- `next_seq` 从 0 开始。`NUMBER.pack(next_seq)` 把编号编码成 4 字节，放在文件数据前面。
- `encode()` 再加上公共报头，包含 `RDT1` 标记、报文类型和 64 位会话 ID。接收端用这些字段识别报文，并检查报文长度。
- 底层套接字是 `socket.AF_INET, socket.SOCK_DGRAM`，实际发送的是 IPv4 UDP 数据报。 [报文格式与编解码](/Users/roya/Desktop/计网实验/rdt.py:19) · [发送分片](/Users/roya/Desktop/计网实验/rdt.py:123)

### 接收端缓存乱序分片

```python
self.buffer[seq] = payload
confirmed = seq
while self.base in self.buffer:
    self.written += self.output.write(self.buffer.pop(self.base))
    self.base += 1
```

`self.base` 是 h1 **下一个期望写入的 SEQ**。`buffer` 是以 SEQ 为键的字典。假如先收到 `SEQ 1` 和 `SEQ 2`，它们会进入字典，`base` 仍为 0。等 `SEQ 0` 到达，`while` 才依次取出并写入 0、1、2。已经写入或已经缓存的重复分片会再次获得 ACK，文件内容只写一次。 [接收缓存、顺序写入与去重](/Users/roya/Desktop/计网实验/rdt.py:221)

## 3. 用 ACK、超时重传和窗口保证可靠传输

### 一个 ACK 同时确认单包和连续分片

```python
return ACK_FIELDS.pack(confirmed, self.base, credit, self.generation)
```

这四个字段分别回答四个问题。

| 字段 | 含义 |
|---|---|
| `confirmed` | 这次单独确认了哪个 SEQ。 |
| `self.base` | 接收端下一个期望的 SEQ。小于它的分片已连续收到。 |
| `credit` | 当前通告给发送端的接收窗口。 |
| `self.generation` | 这份 ACK 的版本号，用于识别较新的窗口信息。 |

例如，`SEQ 2` 先到而 `SEQ 0` 仍缺失，ACK 可以同时携带 `confirmed=2` 和 `base=0`。发送端通过 `pending.pop(ack_seq, None)` 停止 `SEQ 2` 的计时器，同时保持累计确认边界在 0。收到更新的 ACK 后，才用 `base, credit, generation = ...` 更新窗口状态。 [构造 ACK](/Users/roya/Desktop/计网实验/rdt.py:240) · [发送端处理 ACK](/Users/roya/Desktop/计网实验/rdt.py:160)

### 每个等待确认的分片单独计时

```python
pending[next_seq] = InFlight(datagram, sent_at + RTO)
```

这行把分片原文和截止时间存入 `pending`，其中 `RTO = 0.300` 秒。发送端用 `OrderedDict` 管理这些记录，先检查最早到期的一项。到期后执行：

```python
sock.send(flight.datagram)
flight.deadline = now + RTO
flight.attempts += 1
pending.move_to_end(seq)
retransmissions += 1
```

代码重发这一个分片，重新设置截止时间，并把它放到队尾。`sock.settimeout(...)` 让发送端等待 ACK，最早的分片到期后就回来检查。每个分片最多尝试 30 次。**DATA 丢失和 ACK 丢失都可能触发重传**，所以重传次数和转发器记录的数据丢包数可以不同。 [选择重传与定时器](/Users/roya/Desktop/计网实验/rdt.py:136)

### 滑动窗口和接收窗口调整

```python
# 接收端计算通告窗口
return min(self.capacity - len(self.buffer), self.total - self.base)

# 发送端控制新分片的发送范围
while next_seq < min(total, base + send_window, base + credit):
```

- 第一行用**缓冲容量减去已缓存的乱序分片数**，再用剩余分片数限制通告值。
- 第二行限制新分片的编号。`base + send_window` 是发送端允许的右边界，`base + credit` 是接收端允许的右边界，取较小值。
- `base` 随累计 ACK 向前移动，发送窗口也随之向前滑动。已发出但未确认的分片仍按自己的计时器重传，因此即使新数据暂停，缺失分片也能补上。

对应课件的验证是 `drop-data-flow-control`。测试令发送窗口为 32、接收缓冲为 8，并让 r1 丢弃首次发送的 `DATA 0`。`SEQ 1–7` 在 h1 积压时，通告窗口从 **8 降到 1**。`SEQ 0` 重传成功后，h1 连续写入这 8 个分片，释放缓冲，窗口恢复。测试还核查发送端确实因接收额度不足而等待。 [接收窗口计算](/Users/roya/Desktop/计网实验/rdt.py:217) · [发送窗口条件](/Users/roya/Desktop/计网实验/rdt.py:129) · [流控测试](/Users/roya/Desktop/计网实验/bench.py:216)

## 4. 从开始传文件到确认结束

发送端的三个阶段在 `send_file()` 里很清楚：

```python
initial, start_retries = exchange(sock, session, Kind.START, Kind.START_ACK,
                                  FILE_SIZE.pack(size))
credit, = NUMBER.unpack(initial)
stats = send_data(sock, source, size, session, args.window, credit)
_, fin_retries = exchange(sock, session, Kind.FIN, Kind.FIN_ACK)
```

1. **`START / START_ACK`。** h2 告诉 h1 文件大小。h1 创建临时文件，记录对端和会话 ID，然后回复初始接收窗口。
2. **`DATA / ACK`。** h2 按窗口发送，h1 按序写入。`send_data()` 从首个 DATA 发出时开始计时，到全部分片得到确认时返回 `data_seconds`。
3. **`FIN / FIN_ACK`。** h1 只有在 `window.base == window.total` 时才处理 `FIN`。它关闭临时文件、核对写入长度，再用 `os.link()` 发布最终文件并回复 `FIN_ACK`。h1 会继续监听一小段时间，若 `FIN_ACK` 丢失，可以为重复到达的 `FIN` 补发确认。

`exchange()` 负责控制报文的超时重试。`bench.py` 则在整个传输成功后调用 `md5sum`，对比源文件和接收文件的摘要。课件演示还用 `cmp` 对实际保存的两份文件做了逐字节核验。 [发送端三阶段](/Users/roya/Desktop/计网实验/rdt.py:183) · [接收端结束处理](/Users/roya/Desktop/计网实验/rdt.py:278) · [MD5 校验](/Users/roya/Desktop/计网实验/bench.py:152)

## 5. 用代码实现 10 Mbps、延迟和丢包

`relay.py` 的 `Direction.enqueue()` 决定一个报文**何时转发，以及是否丢弃**。先看队列和限速：

```python
while self.queue and self.queue[0] <= now:
    self.queue.popleft()
if len(self.queue) >= self.capacity:
    stats['queue_drops'] += 1
    return ()

wire_bytes = len(datagram) + IPV4_UDP_BYTES
serial_ns = (wire_bytes * 8 * NS_PER_SECOND + self.bitrate - 1) // self.bitrate
finishes = (self.queue[-1] if self.queue else now) + serial_ns
self.queue.append(finishes)
```

1. 先移走已经完成发送的报文。如果队列仍满，记一次 `queue_drops`。实验的队列容量是**每方向 128 包**。
2. `wire_bytes` 包含完整的应用层报文，再加上 IPv4 和 UDP 首部的 **28 字节**。
3. `serial_ns` 是按链路速率计算的发送时间。一个携带 1200 字节文件数据的完整 DATA 报文，在 10 Mbps 下需要约 **1 ms** 才能发完。
4. `finishes` 是这个包的发送完成时间。队列有积压时，它要等前面的包发完再占用链路。

通过队列后，才执行随机丢包和传播延迟：

```python
if self.random.random() < self.loss:
    stats['random_drops'] += 1
    return ()

arrival = finishes + self.delay_ns
```

5% 在初始化时转换成 `0.05`。报文即使随后随机丢失，也已经占用上面的发送时间。成功报文加入按 `arrival` 排序的堆，到时才调用 `sendto()`。因此设为**单向 20 ms**时，DATA 和 ACK 各经过一次 20 ms，往返还要加上排队与报文发送时间。 [限速、队列与随机丢包](/Users/roya/Desktop/计网实验/relay.py:65) · [按到达时间转发](/Users/roya/Desktop/计网实验/relay.py:137)

## 6. 完成验证、测量和绘图

| 命令 | 关键代码做了什么 |
|---|---|
| `bench.py selftest` | 启动真实 UDP 子进程，用 `drop:DATA:0`、`drop:ACK:2`、`delay:DATA:0` 等规则制造可验证的故障。每条规则匹配一次后移除，再检查重传、乱序、窗口和 MD5 是否符合预期。 |
| `bench.py example` | `make_input()` 用固定输入和 `shake_256` 生成 10 MiB 文件。`example()` 把它交给 `run_trial()`，传输后可保留发送文件、接收文件和校验清单。 |
| `bench.py matrix` | 用 `DELAYS × LOSSES × WINDOWS × SEEDS` 构造 **216 次试验**。每轮新建三端进程，共用同一个确定生成的 2 MiB 测试文件。每完成一次就写入一行 CSV。 |
| `bench.py plot` | `summarize()` 按延迟、丢包率和发送窗口分组，计算成功试次的均值和样本标准差。`plot()` 按延迟分三张子图，每张画三条丢包率曲线。 |

[故障规则](/Users/roya/Desktop/计网实验/relay.py:44) · [生成测试文件](/Users/roya/Desktop/计网实验/bench.py:112) · [性能矩阵](/Users/roya/Desktop/计网实验/bench.py:313) · [汇总与绘图](/Users/roya/Desktop/计网实验/bench.py:351)

**计算有效吞吐量**用的是下面两行。`size` 是文件字节数，`data_seconds` 来自发送端实际计时。乘 8 转为比特，除以 `10 ** 6` 转成 Mbps。

```python
goodput = size * 8 / row['data_seconds'] / 10 ** 6
row.update(goodput_mbps=goodput, gap_mbps=RATE_MBPS - goodput)
```

在保存的 10 MiB 演示中，数据阶段为 **17.43 秒**，有效吞吐量 **4.81 Mbps**，比 10 Mbps 链路上限低 **5.19 Mbps**。 [吞吐量计算代码](/Users/roya/Desktop/计网实验/bench.py:189) · [演示记录](/Users/roya/Desktop/计网实验/results/demo/example.csv)

**选窗口**时，代码先找到同一条件下三次都成功的窗口，再用 `best = max(...)` 找最高平均吞吐量，按窗口从小到大选出第一个达到 `0.95 * best` 的窗口。以 **5 ms、0.1% 丢包**为例，128、256、512 包对应的平均吞吐量是 **8.75、7.90、6.47 Mbps**。结合 `relay.py` 的队列满分支和 `rdt.py` 的超时重传，可以解释这个下降：更大的窗口会形成更长的发送突发，超过队列容量后，丢失的分片还要等待超时并占用额外传输时间。 [窗口选择代码](/Users/roya/Desktop/计网实验/bench.py:383) · [实测汇总](/Users/roya/Desktop/计网实验/results/summary.csv)

---

## 用户

到现在的实验成果是否满足了前面我发的实验要求

---

## Codex 进度

我会再对照课件逐项核验当前文件，确认协议测试、10 MiB 演示和性能曲线都有完整证据。

---

## Codex

**满足。** 按你发的三页课件核对，协议实现、性能测试和 10 MiB 传输演示都有可复验的结果。

| 课件要求 | 当前成果 |
|---|---|
| 用 **SEQ、ACK 和超时重传**实现可靠传输 | 已实现乱序缓存、按序写入、单包与累计确认，以及 300 ms 超时选择重传。6 项正确性测试全部通过。 [协议源码](/Users/roya/Desktop/计网实验/rdt.py) · [测试记录](/Users/roya/Desktop/计网实验/results/correctness.csv) |
| 实现**滑动窗口和接收窗口调整** | 首包丢失测试中，乱序分片占用接收缓冲，通告窗口从 8 包降到 1 包，缺口补齐后恢复。 [流控测试](/Users/roya/Desktop/计网实验/bench.py:216) |
| 在 **5–50 ms、0.1%–5%** 条件下测试不同发送窗口 | 已覆盖 3 种延迟、3 种丢包率和 8 种发送窗口，每组重复 3 次，**216 次传输均通过 MD5 校验**。 [原始数据](/Users/roya/Desktop/计网实验/results/matrix.csv) |
| 绘制曲线、选择窗口并解释窗口是否越大越好 | 已生成带标准差的曲线并给出九组推荐窗口。以 5 ms、0.1% 丢包为例，窗口从 128 增至 512 包时，吞吐量从 **8.75 降至 6.47 Mbps**，同时出现更多队列丢包。 [曲线](/Users/roya/Desktop/计网实验/results/goodput.png) · [窗口汇总](/Users/roya/Desktop/计网实验/results/summary.csv) |
| 按拓扑传约 10 MB 文件，验证完整性并比较带宽 | 用 Mac 上三个独立进程实现 `h2 → r1 → h1`。在 **10 Mbps、20 ms、5% 丢包**下传输了 10 MiB。这次复核中，收发文件再次通过 `md5sum` 和 `cmp`。实测 **4.81 Mbps**，距链路上限 **5.19 Mbps**。 [拓扑与运行说明](/Users/roya/Desktop/计网实验/README.md) · [演示记录](/Users/roya/Desktop/计网实验/results/demo/example.csv) |

课件将 Mininet 列为可选。本次采用的是你选定的 **macOS 本机回环方案**。

---

## 用户

本机回环是否满足网络要求

---

## Codex

**按你发的课件，本机回环加弱网转发器满足网络要求。** 课件把 Mininet 列为可选，要求是在可控的带宽、延迟和丢包条件下，验证可靠传输并测量吞吐量。

本实验在 `127.0.0.1` 上运行三个独立的 UDP 进程，对应 **h2 发送端 → r1 转发器 → h1 接收端**。DATA 和 ACK 都经过 r1。**回环地址负责让进程通信，10 Mbps 限速、单向延迟、随机丢包和队列溢出由 r1 实现。** 演示使用单向 20 ms、每方向 5% 丢包，性能矩阵覆盖单向 5–50 ms、每方向 0.1%–5% 丢包。 [拓扑与运行说明](/Users/roya/Desktop/计网实验/README.md) · [链路实现](/Users/roya/Desktop/计网实验/relay.py:65)

吞吐量是在这套模拟链路上实际收发文件、计时和校验得到的。

---

## 用户

介绍一下本次实验的架构，再分别从不同代码文件开始解释代码

---

## Codex 进度

我会先画出发送端、转发器和接收端的关系，再沿着一次文件传输，分别解释 `rdt.py`、`relay.py` 和 `bench.py`。

---

## Codex

## 实验架构

本实验用 **三个独立的 UDP 进程**在 Mac 上复现课件的 `h2 → r1 → h1` 拓扑。`h2` 从本地文件读数据，`r1` 模拟弱网链路，`h1` 把收到的分片按序写回文件。三个进程通过 `127.0.0.1` 通信，DATA 和反向返回的 ACK 都经过 `r1`。 [拓扑与运行说明](/Users/roya/Desktop/计网实验/README.md:31)

```mermaid
flowchart LR
    S["h2 发送端<br/>rdt.py send"] -->|DATA| R["r1 弱网转发器<br/>relay.py"]
    R -->|DATA| D["h1 接收端<br/>rdt.py recv"]
    D -->|ACK| R
    R -->|ACK| S
```

手动运行时，先启动监听 UDP `5001` 的接收端，再启动面向发送端监听 `5000` 的转发器，最后让发送端向 `5000` 发包。自动测试沿用这个启动顺序，由 `bench.py` 请求系统分配端口、等待进程就绪，并在传输结束后收集结果。 [进程启动代码](/Users/roya/Desktop/计网实验/bench.py:128)

## 1. `rdt.py` 实现可靠文件传输

### 从哪里进入协议

`main()` 根据 `send` 或 `recv` 命令选择发送端或接收端。`send_file()` 把一次传输分成三个阶段。

1. **建立会话。** 生成 64 位会话 ID，发送带文件长度的 `START`，从 `START_ACK` 取出接收端通告的初始窗口。
2. **传输数据。** 调用 `send_data()`，按最多 1200 字节切分文件，给分片加上从 0 开始的序号。
3. **结束传输。** 所有分片确认后发送 `FIN`，收到 `FIN_ACK` 后记录传输成功。`exchange()` 负责两次控制报文交换，单轮等待 300 ms，同一报文最多发送 30 次。 [发送入口](/Users/roya/Desktop/计网实验/rdt.py:183) · [控制报文重试](/Users/roya/Desktop/计网实验/rdt.py:100)

### 发送端怎样滑动窗口和重传

`send_data()` 里最关键的是决定**下一片还能不能发**的条件。

```python
while next_seq < min(total, base + send_window, base + credit):
```

`next_seq` 是下一片尚未发送的序号，`base` 是累计确认边界，`send_window` 是命令行设定的发送窗口，`credit` 是接收端通告的窗口。例如 `base = 0`、发送窗口为 32、接收端通告为 8 时，第一批只能发送 `SEQ 0–7`。每发一片，程序把原报文和超时时刻存入 `pending`。 [发送窗口代码](/Users/roya/Desktop/计网实验/rdt.py:123)

收到 ACK 后，`ack_seq` 用于单独确认某一片并移除它的计时记录。`ack_base` 表示接收端下一片期望的序号，同时确认它之前的所有分片。发送端根据有效的新版本 ACK 推进 `base` 和更新 `credit`，避免迟到的 ACK 覆盖较新的窗口。`pending` 的队头最先到期，到期时只重发该分片，更新计时后将它移到队尾。 [超时重传](/Users/roya/Desktop/计网实验/rdt.py:145) · [ACK 处理](/Users/roya/Desktop/计网实验/rdt.py:160)

### 接收端怎样还原文件

`ReceiveWindow.accept()` 用字典 `buffer` 暂存乱序分片。`self.base` 指向下一片应该写入文件的序号。每收到一片，就检查从 `self.base` 开始能连续写出多少片。已经写入或已经缓存的分片再次到达时，接收端补回 ACK，避免重复写入。通告窗口由**剩余缓存容量**和**尚未顺序交付的分片数**共同限制。 [接收窗口代码](/Users/roya/Desktop/计网实验/rdt.py:204)

例如，**首包 `DATA 0` 丢失**时，接收端先缓存 `SEQ 1–7`，8 包的缓冲只剩 1 个位置，因此通告窗口降到 1。发送端可以分别确认 `SEQ 1–7`，而累计确认边界仍停在 0。`DATA 0` 超时重传到达后，接收端按序写出 `SEQ 0–7`，释放缓存并恢复窗口。这组测试实际只重传了 1 次。 [正确性测试数据](/Users/roya/Desktop/计网实验/results/correctness.csv:4)

数据先写进 `.part` 临时文件。收齐分片、收到 `FIN` 并核对字节数后，`receive_file()` 才发布目标文件。完成后还会等待约 10 秒，以便 `FIN_ACK` 丢失时能对重复的 `FIN` 再次应答。 [接收与文件发布](/Users/roya/Desktop/计网实验/rdt.py:278)

## 2. `relay.py` 模拟双向弱网

`relay()` 创建正向和反向两个 `Direction` 实例，分别维护发送队列、随机数生成器和丢包计数。每个方向按实验配置模拟 **10 Mbps 带宽、128 包发送队列、指定的单向延迟和丢包率**。转发器有两个 UDP 套接字，分别与发送端和接收端通信。 [双向转发初始化](/Users/roya/Desktop/计网实验/relay.py:111)

一包到达后，`Direction.enqueue()` 按下面的顺序处理。

1. **清理队列。** 移除已经完成发送的包。队列仍满时丢弃新包，增加 `queue_drops`。
2. **计算发送时间。** 报文长度加上 28 字节的 IPv4/UDP 首部，再按链路速率换算出发送耗时。队列里有其他报文时，要等前面的包发完。
3. **判断丢包。** 入队后的报文还可能被故障规则或随机抽样丢弃。此时仍占用已经分配的链路发送时间。
4. **安排转发。** 把发送完成时刻加上单向传播延迟，得到预计到达时刻。主循环用最小堆按时取出报文并转给另一端。 [排队、限速与丢包](/Users/roya/Desktop/计网实验/relay.py:78) · [到期转发](/Users/roya/Desktop/计网实验/relay.py:137)

`Faults.match()` 用来做可重复的正确性测试。例如 `drop:DATA:0` 匹配到第一个 `DATA 0` 后即移除这条规则，之后重传的 `DATA 0` 可以继续走正常的转发流程。 [故障注入代码](/Users/roya/Desktop/计网实验/relay.py:44)

## 3. `bench.py` 自动运行、校验和统计

`run_trial()` 是单次实验的入口。它启动接收端和转发器，读到各自的 `ready` 事件后再启动发送端。输入文件由 `make_input()` 用固定输入生成，因此同一尺寸可以复用一致的内容。传输结束后，脚本检查收发进程的完成事件、文件长度和两份文件的 MD5，再把耗时、重传和双向丢包等数据写入结果。 [生成输入文件](/Users/roya/Desktop/计网实验/bench.py:112) · [单次实验流程](/Users/roya/Desktop/计网实验/bench.py:128)

| 子命令 | 对应函数 | 负责什么 |
| --- | --- | --- |
| `selftest` | `selftest()` | 检查空文件、末尾短分片、DATA 或 ACK 丢失、乱序和重复，以及接收窗口变化 |
| `example` | `example()` | 运行 10 MiB 文件演示，可保留原文件、接收文件和 MD5 清单 |
| `matrix` | `matrix()` | 组合 3 档延迟、3 档丢包率、8 档窗口和 3 个种子，共 216 次测量 |
| `plot` | `summarize()`、`plot()` | 计算平均吞吐量和样本标准差，选出推荐窗口并画图 |

[正确性测试](/Users/roya/Desktop/计网实验/bench.py:216) · [10 MiB 演示](/Users/roya/Desktop/计网实验/bench.py:263) · [性能矩阵](/Users/roya/Desktop/计网实验/bench.py:313) · [汇总与绘图](/Users/roya/Desktop/计网实验/bench.py:351)

有效吞吐量按 **文件字节数 × 8 ÷ 数据阶段耗时 ÷ 10⁶** 计算，单位是 Mbps。数据阶段从首个 DATA 发出到全部分片确认，包含等待 ACK 和重传的时间。推荐窗口在每种链路条件下单独选取，取三次都成功、且平均吞吐量达到该组最高值 **95%** 的最小窗口。以 **5 ms、0.1% 丢包**为例，128 包测得 **8.75 Mbps**，512 包则降到 **6.47 Mbps**，同时平均队列丢包从 0 增到约 1590 个。这个结果把三份代码连了起来：`rdt.py` 的大发送窗口让分片集中发出，`relay.py` 的有限队列发生溢出，`bench.py` 记录到的重传和有效吞吐量随之变化。 [吞吐量计算](/Users/roya/Desktop/计网实验/bench.py:189) · [分组实测数据](/Users/roya/Desktop/计网实验/results/summary.csv:7)

---

## 用户

请对这次实验的代码内容进行优化，并给出实验代码的结构介绍和代码解释，对于关键的地方进行细致的解释

---

## Codex 进度

我会先检查收发协议、弱网转发和测试脚本，找出能用具体场景验证的问题。优化后会重跑测试，再按文件讲解关键代码。

---

## Codex 进度

我发现接收端会把按序到达的分片先放进字典再立刻取出，测试脚本也会为每次 MD5 校验启动外部进程。我会减少这两处开销，并把发送端的超时重传逻辑单独提出来，方便对照协议流程阅读。

---

## 用户

取消刚才的改动，针对现有的实验代码，对实验代码部分进行结构介绍和代码解释，对于关键核心的地方再进行细致的解释

---

## Codex 进度

我会先撤回刚才对三个 Python 文件和 README 的修改，用修改前的校验值确认恢复，再按原版代码讲解架构和核心流程。

---

## Codex

刚才的改动已经全部撤销。`rdt.py`、`relay.py`、`bench.py` 和 `README.md` 均已恢复，SHA-256 校验值与修改前完全一致。

下面结合你现有的实验代码，从**整体架构、代码文件结构、核心函数、可靠传输机制、弱网模拟、性能测试**六个方面进行讲解。重点解释每段关键代码为什么这样写，以及它在实际传输过程中起什么作用。

# 一、实验整体架构

## 1.1 网络拓扑结构

本次实验在 Mac 上运行三个独立的 Python 进程，通过本机回环地址 `127.0.0.1` 进行 UDP 通信，模拟课件要求的网络拓扑。

![UDP实验网络拓扑](/Users/roya/Desktop/计网实验/results/udp-topology-diagram.png)

三个节点分别承担以下职责。

| 节点 | 对应程序 | 主要职责 |
|---|---|---|
| h2 发送端 | `rdt.py send` | 文件分片、发送数据、处理 ACK、超时重传 |
| r1 转发器 | `relay.py` | 模拟带宽限制、网络延迟、随机丢包和队列溢出 |
| h1 接收端 | `rdt.py recv` | 接收数据、乱序缓存、顺序写入、返回 ACK |

此外还有一个自动化实验管理程序 `bench.py`，负责启动上述三个进程，设置实验参数，校验传输结果，统计吞吐量和绘制曲线。

## 1.2 软件架构

整个实验的软件架构可以分成三个部分。

```mermaid
flowchart TB
    A["bench.py<br/>自动化实验管理"]

    A --> B["rdt.py send<br/>发送端"]
    A --> C["relay.py<br/>弱网转发器"]
    A --> D["rdt.py recv<br/>接收端"]

    B -->|DATA| C
    C -->|DATA| D
    D -->|ACK| C
    C -->|ACK| B

    B -.->|发送耗时、重传次数| E["实验数据统计"]
    C -.->|随机丢包、队列丢包| E
    D -.->|接收结果、乱序数量| E

    E --> F["MD5 文件校验"]
    F --> G["CSV 实验数据"]
    G --> H["吞吐量曲线与窗口选择"]
```

其中：

- **可靠传输协议层**由 `rdt.py` 实现，解决 UDP 数据丢失、乱序和重复的问题。
- **网络环境模拟层**由 `relay.py` 实现，提供可控的网络环境。
- **实验管理与分析层**由 `bench.py` 实现，负责自动化测试和数据分析。

这样设计的好处是可以独立改变网络环境参数，同时复用同一套可靠传输协议，方便进行对照实验。

---

# 二、实验代码文件结构

本次实验的核心代码共有三个 Python 文件，总计 1040 行。

| 文件 | 代码行数 | 功能 | 重要程度 |
|---|---:|---|---|
| [rdt.py](/Users/roya/Desktop/计网实验/rdt.py) | 363 | 可靠数据传输协议 | ★★★★★ |
| [relay.py](/Users/roya/Desktop/计网实验/relay.py) | 205 | 弱网链路模拟 | ★★★★ |
| [bench.py](/Users/roya/Desktop/计网实验/bench.py) | 472 | 自动化测试与性能分析 | ★★★★ |

项目中与实验直接相关的文件结构如下。

```text
计网实验/
├── rdt.py                      可靠传输协议
├── relay.py                    弱网转发器
├── bench.py                    自动化实验程序
├── README.md                   运行说明
│
├── results/
│   ├── correctness.csv         协议正确性测试
│   ├── matrix.csv              216 次性能测试数据
│   ├── summary.csv             吞吐量汇总及推荐窗口
│   ├── goodput.png             吞吐量曲线
│   │
│   └── demo/
│       ├── input-10485760.bin  发送文件
│       ├── received.bin        接收文件
│       ├── checksums.md5       文件校验结果
│       └── example.csv         单次传输结果
│
└── UDP链路实验室.html           实验演示网页
```

建议按照 `rdt.py → relay.py → bench.py` 的顺序理解实验代码。先弄清楚文件怎样可靠传输，再了解网络如何产生丢包和延迟，最后理解实验结果是怎样测量出来的。

# 三、rdt.py——可靠数据传输协议

这是本次实验最核心的代码文件，课件要求实现的 SEQ、ACK、超时重传、滑动窗口和接收窗口调整都在这里完成。

## 3.1 代码结构

| 代码位置 | 函数或类 | 作用 |
|---|---|---|
| 第 19–29 行 | 全局常量 | 设置分片大小、超时时间和报文格式 |
| 第 32–47 行 | `Kind` | 定义报文类型 |
| 第 54–74 行 | `encode()`、`decode()` | 报文封装与解析 |
| 第 77–82 行 | `segment_count()`、`segment_size()` | 计算分片数量和长度 |
| 第 85–93 行 | `udp_socket()` | 创建 UDP 套接字 |
| 第 100–113 行 | `exchange()` | 控制报文交互与重试 |
| 第 117–120 行 | `InFlight` | 保存未确认分片 |
| 第 123–180 行 | `send_data()` | 滑动窗口、ACK 处理、超时重传 |
| 第 183–201 行 | `send_file()` | 发送端整体流程 |
| 第 204–246 行 | `ReceiveWindow` | 乱序缓存、按序交付、流量控制 |
| 第 249–318 行 | `receive_file()` | 接收端整体流程 |
| 第 331–363 行 | `main()` | 命令行参数解析及程序入口 |

其中最需要掌握的是 `send_data()` 和 `ReceiveWindow`。

## 3.2 协议整体工作流程

![可靠传输流程图](/Users/roya/Desktop/计网实验/results/udp-reliable-transfer-flowchart.png)

协议运行分成三个阶段。

```mermaid
sequenceDiagram
    participant S as 发送端 h2
    participant R as 转发器 r1
    participant D as 接收端 h1

    S->>R: START 文件大小
    R->>D: START
    D->>R: START_ACK 初始窗口
    R->>S: START_ACK

    Note over S,D: 开始传输数据

    S->>R: DATA 0
    R--xD: DATA 0 丢失
    S->>R: DATA 1
    R->>D: DATA 1
    D->>R: ACK 1
    R->>S: ACK 1

    Note over S: DATA 0 超时 300ms

    S->>R: 重传 DATA 0
    R->>D: DATA 0
    Note over D: 按序写入 DATA 0、1
    D->>R: ACK 0 累计边界推进
    R->>S: ACK

    Note over S,D: 所有数据确认完成

    S->>R: FIN
    R->>D: FIN
    D->>R: FIN_ACK
    R->>S: FIN_ACK
```

下面按照实际代码解释各个过程。

---

## 3.3 定义协议参数

[查看源码 rdt.py 第 19 行](/Users/roya/Desktop/计网实验/rdt.py:19)

```python
PAYLOAD_SIZE = 1200
RTO = 0.300
MAX_ATTEMPTS = 30
RECEIVER_LINGER = RTO * MAX_ATTEMPTS + 1
MAX_WINDOW = 65535
NO_SEQ = (1 << 32) - 1
```

| 参数 | 数值 | 含义 |
|---|---:|---|
| `PAYLOAD_SIZE` | 1200 | 一个数据分片最多携带的文件字节数 |
| `RTO` | 0.300 | 重传超时时间，单位为秒 |
| `MAX_ATTEMPTS` | 30 | 单个报文最多发送次数 |
| `RECEIVER_LINGER` | 10 | 接收端完成后的等待时间，单位为秒 |
| `MAX_WINDOW` | 65535 | 程序允许的最大窗口 |
| `NO_SEQ` | 4294967295 | 表示本次没有有效的单包确认 |

### 为什么每个分片设置为 1200 字节？

假设需要发送一个 10 MiB 文件。

```text
文件大小 = 10 × 1024 × 1024
         = 10,485,760 字节

分片数量 = 向上取整(10,485,760 ÷ 1200)
         = 8739 个分片
```

每个分片还要携带网络协议首部。

| 组成部分 | 大小 |
|---|---:|
| IPv4 首部 | 20 字节 |
| UDP 首部 | 8 字节 |
| 自定义协议首部 | 13 字节 |
| SEQ 序列号 | 4 字节 |
| 文件数据 | 1200 字节 |
| 合计 | **1245 字节** |

1245 字节小于常见以太网 MTU 的 1500 字节，可以降低发生 IP 分片的可能性。

### 为什么设置 300 ms 超时？

本实验最大单向传播延迟为 50 ms，正常情况下往返传播时间约为 100 ms。

设置 300 ms 可以给报文排队、链路发送以及进程调度预留一定时间，也方便在不同实验条件下保持统一的重传参数。

这个固定值是本实验的设计选择。它也会影响最终性能，尤其是在低延迟链路上，丢包后等待 300 ms 的代价比较明显。

---

## 3.4 自定义报文格式

[查看源码 rdt.py 第 25 行](/Users/roya/Desktop/计网实验/rdt.py:25)

```python
HEADER = struct.Struct('!4sBQ')
FILE_SIZE = struct.Struct('!Q')
NUMBER = struct.Struct('!I')
ACK_FIELDS = struct.Struct('!IIIQ')
MAGIC = b'RDT1'
```

这里使用 Python 的 `struct` 模块，将整数、字符串等数据转换成具有固定格式的二进制字节，方便 UDP 发送和解析。

### ① 公共首部 HEADER

```python
HEADER = struct.Struct('!4sBQ')
```

各个字符的含义如下。

| 字符 | 含义 | 字节数 |
|---|---|---:|
| `!` | 网络字节序，大端模式 | 0 |
| `4s` | 固定长度字节串 | 4 |
| `B` | 无符号整数 | 1 |
| `Q` | 64 位无符号整数 | 8 |

因此公共首部一共占 13 字节。

```text
┌──────────────┬──────────────┬─────────────────────┐
│ MAGIC        │ Kind         │ Session ID          │
│ 协议标记      │ 报文类型      │ 会话编号             │
│ 4 字节       │ 1 字节       │ 8 字节              │
└──────────────┴──────────────┴─────────────────────┘
```

`MAGIC` 固定为 `RDT1`，用于识别本实验的协议报文。

`Session ID` 用于区分不同的文件传输任务，避免上一次传输中迟到的数据干扰当前传输。

### ② 定义六种报文类型

[查看源码 rdt.py 第 32 行](/Users/roya/Desktop/计网实验/rdt.py:32)

```python
class Kind(IntEnum):
    START = 1
    START_ACK = 2
    DATA = 3
    ACK = 4
    FIN = 5
    FIN_ACK = 6
```

| 报文类型 | 发送方向 | 用途 |
|---|---|---|
| START | 发送端 → 接收端 | 告知文件大小，建立会话 |
| START_ACK | 接收端 → 发送端 | 确认会话，返回初始窗口 |
| DATA | 发送端 → 接收端 | 传输文件分片 |
| ACK | 接收端 → 发送端 | 确认分片并通告接收窗口 |
| FIN | 发送端 → 接收端 | 请求结束传输 |
| FIN_ACK | 接收端 → 发送端 | 确认文件接收完成 |

### ③ ACK 报文格式（重点）

```python
ACK_FIELDS = struct.Struct('!IIIQ')
```

ACK 报文体包含四个字段。

```text
┌──────────┬──────────┬────────────┬────────────┐
│ ack_seq  │ ack_base │ advertised │ generation │
│ 单包确认  │ 累计确认  │ 接收窗口    │ ACK版本号   │
│ 4 字节   │ 4 字节   │ 4 字节     │ 8 字节     │
└──────────┴──────────┴────────────┴────────────┘
```

假设接收端返回：

```python
ACK = (3, 1, 6, 4)
```

它表达的含义为：

- `ack_seq = 3`，第 3 号分片已经收到。
- `ack_base = 1`，接收端当前还在等待第 1 号分片，序号小于 1 的数据已经按序交付。
- `advertised = 6`，当前通告窗口为 6 包。
- `generation = 4`，这是当前会话生成的第 4 个数据 ACK。

**这四个字段同时承担可靠传输和流量控制的职责，是整个协议设计中的关键。**

---

## 3.5 创建 UDP 套接字

[查看源码 rdt.py 第 85 行](/Users/roya/Desktop/计网实验/rdt.py:85)

```python
def udp_socket(address):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF,
                        1024 * 1024)
        sock.bind(address)
    except OSError:
        sock.close()
        raise
    return sock
```

逐行理解：

```python
socket.AF_INET
```

使用 IPv4 地址。

```python
socket.SOCK_DGRAM
```

使用数据报套接字，也就是 UDP。

```python
sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF,
                1024 * 1024)
```

向操作系统申请 1 MiB 的套接字接收缓冲区，减少短时间大量 UDP 报文到达时发生额外丢包的可能性。

```python
sock.bind(address)
```

将套接字绑定到指定 IP 地址和端口。

例如接收端绑定：

```python
("127.0.0.1", 5001)
```

需要注意，操作系统的套接字接收缓冲区和后面自己实现的 512 包接收窗口属于不同层次。前者由操作系统管理，后者由本实验协议管理。

---

## 3.6 建立会话与结束传输

[查看源码 rdt.py 第 183 行](/Users/roya/Desktop/计网实验/rdt.py:183)

发送端的整体流程由 `send_file()` 控制。下面摘取其中的主要语句。

```python
session = secrets.randbits(64)

size = os.fstat(source.fileno()).st_size
total = segment_count(size)

sock.connect((args.host, args.port))

initial, start_retries = exchange(
    sock, session, Kind.START, Kind.START_ACK,
    FILE_SIZE.pack(size)
)

credit, = NUMBER.unpack(initial)

stats = send_data(
    sock, source, size, session, args.window, credit
)

_, fin_retries = exchange(
    sock, session, Kind.FIN, Kind.FIN_ACK
)
```

### 第一步，生成会话编号

```python
session = secrets.randbits(64)
```

为本次文件传输随机生成一个 64 位整数。

发送端和接收端后续通过这个编号判断报文是否属于当前会话。

### 第二步，获取文件大小

```python
size = os.fstat(source.fileno()).st_size
```

读取文件总字节数，接收端需要根据这个数值判断文件是否收齐。

### 第三步，指定 UDP 通信对象

```python
sock.connect((args.host, args.port))
```

UDP 的 `connect()` 在这里用于指定默认通信目标，后续可以直接调用 `send()` 和 `recv()`。

它本身不会执行 TCP 那样的三次握手。本实验通过 `START` 和 `START_ACK` 在应用层建立会话。

### 第四步，建立会话

```python
initial, start_retries = exchange(
    sock, session, Kind.START, Kind.START_ACK,
    FILE_SIZE.pack(size)
)
```

发送端发送文件大小，等待接收端确认。

```python
credit, = NUMBER.unpack(initial)
```

解析接收端返回的初始窗口大小。

### 第五步，发送全部数据

```python
stats = send_data(
    sock, source, size, session, args.window, credit
)
```

进入整个协议最核心的函数，开始执行文件分片、滑动窗口发送、ACK 处理和超时重传。

### 第六步，结束会话

```python
_, fin_retries = exchange(
    sock, session, Kind.FIN, Kind.FIN_ACK
)
```

所有分片确认之后，通知接收端结束文件传输。

---

# 四、核心机制一：滑动窗口与选择重传

这是本次实验最值得重点掌握的部分。

对应函数为 [send_data()](/Users/roya/Desktop/计网实验/rdt.py:123)。

## 4.1 为什么需要滑动窗口？

如果每发送一个数据包，都必须等待该包的 ACK 返回，才能发送下一个数据包，这种方式称为停等协议。

假设单向延迟为 20 ms，往返传播时间约为 40 ms，每次发送 1200 字节。

仅考虑传播延迟，理论有效吞吐量约为：

```text
1200 × 8 ÷ 0.04 = 240000 bit/s
                  = 0.24 Mbps
```

即使链路带宽达到 10 Mbps，停等传输也只能利用其中很小的一部分。

滑动窗口允许发送端在等待 ACK 的过程中继续发送其他分片。

```text
停等协议，窗口为 1

发送端                         接收端
  │──── DATA 0 ────────────────▶│
  │◀─────────────── ACK 0 ─────│
  │──── DATA 1 ────────────────▶│
  │◀─────────────── ACK 1 ─────│
  │──── DATA 2 ────────────────▶│


滑动窗口，窗口为 4

发送端                         接收端
  │──── DATA 0 ────────────────▶│
  │──── DATA 1 ────────────────▶│
  │──── DATA 2 ────────────────▶│
  │──── DATA 3 ────────────────▶│
  │◀─────────────── ACK 0 ─────│
  │──── DATA 4 ────────────────▶│
```

这样可以减少发送端等待确认时的链路空闲时间。

## 4.2 初始化发送窗口

```python
total = segment_count(size)

base = next_seq = generation = retransmissions = credit_stalls = 0

start = None

pending = OrderedDict()
```

这些变量的意义必须理解。

| 变量 | 含义 |
|---|---|
| `total` | 文件总分片数量 |
| `base` | 当前发送窗口左边界 |
| `next_seq` | 下一个尚未发送的分片序号 |
| `generation` | 已采纳的最新 ACK 版本号 |
| `retransmissions` | 数据重传次数 |
| `credit_stalls` | 因接收窗口限制而暂停新发的计数 |
| `pending` | 已发送但尚未确认的分片集合 |
| `start` | 数据阶段开始时间 |

例如：

```text
发送窗口大小 = 4

序号    0   1   2   3   4   5   6   7   8
状态    ✓   ✓   发  发  发  待  -   -   -
               └───────────┘
                当前发送窗口

base = 2
next_seq = 5
```

此时序号 0、1 已经得到累计确认，2、3、4 已发出，5 还可以继续发送。

## 4.3 控制发送窗口大小（核心代码）

[查看源码 rdt.py 第 130 行](/Users/roya/Desktop/计网实验/rdt.py:130)

```python
while next_seq < min(total,
                     base + send_window,
                     base + credit):
```

这是整个发送端最重要的判断条件之一。

它同时考虑三种限制。

```python
total
```

限制发送序号不能超过文件总分片数。

```python
base + send_window
```

限制发送端配置的最大发送范围。

```python
base + credit
```

限制接收端当前允许的发送范围。

实际窗口大小可以理解为：

```text
有效窗口 = min(发送窗口, 接收端通告窗口)
```

例如：

| 发送窗口 | 接收端通告窗口 | 有效窗口上限 |
|---:|---:|---:|
| 32 | 512 | 32 |
| 128 | 512 | 128 |
| 256 | 512 | 256 |
| 32 | 8 | 8 |
| 32 | 1 | 1 |

这里的有效窗口表示从 `base` 开始允许发送的序号范围，已经发出去的分片也会影响能否继续发送新分片。

这部分代码实现了课件要求的**滑动窗口和接收流量控制**。

## 4.4 文件分片与数据发送

```python
expected = segment_size(size, next_seq)

payload = source.read(expected)

if len(payload) != expected:
    raise TransferError('input file shrank during transfer')

datagram = encode(
    Kind.DATA,
    session,
    NUMBER.pack(next_seq) + payload
)

sent_at = time.monotonic()

if start is None:
    start = sent_at

sock.send(datagram)

pending[next_seq] = InFlight(
    datagram, sent_at + RTO
)

next_seq += 1
```

### ① 计算当前分片长度

```python
expected = segment_size(size, next_seq)
```

对应函数为：

```python
def segment_size(size, seq):
    return min(PAYLOAD_SIZE, size - seq * PAYLOAD_SIZE)
```

例如文件总大小为 2401 字节。

| 分片序号 | 数据长度 |
|---|---:|
| SEQ 0 | 1200 字节 |
| SEQ 1 | 1200 字节 |
| SEQ 2 | 1 字节 |

这样可以正确处理最后一个长度不足 1200 字节的分片。

### ② 封装数据包

```python
NUMBER.pack(next_seq) + payload
```

将序列号转换成 4 字节二进制数据，再与文件内容拼接。

随后通过 `encode()` 加上公共首部。

```text
┌──────────────┬──────────────┬──────────────────┐
│ 公共首部      │ SEQ          │ 文件数据          │
│ 13 字节      │ 4 字节       │ 最多 1200 字节    │
└──────────────┴──────────────┴──────────────────┘
```

### ③ 记录发送时间

```python
sent_at = time.monotonic()
```

使用单调时钟记录发送时刻。

单调时钟适合计算时间间隔，可以避免系统时间调整影响超时判断。

### ④ 保存未确认的数据包

```python
pending[next_seq] = InFlight(
    datagram, sent_at + RTO
)
```

对应的数据结构为：

```python
@dataclass
class InFlight:
    datagram: bytes
    deadline: float
    attempts: int = 1
```

每个未确认分片保存三项信息。

| 字段 | 用途 |
|---|---|
| `datagram` | 保存完整报文，以便重传 |
| `deadline` | 当前分片的超时时刻 |
| `attempts` | 当前分片已经发送的次数 |

假设连续发送三个分片，内存中大致形成这样的记录。

| SEQ | 发送时间 | 超时时刻 | 已发送次数 |
|---:|---:|---:|---:|
| 0 | 1.000 s | 1.300 s | 1 |
| 1 | 1.001 s | 1.301 s | 1 |
| 2 | 1.002 s | 1.302 s | 1 |

每个数据包拥有独立的超时时刻，这为实现选择重传提供了基础。

---

## 4.5 超时重传机制（核心代码）

[查看源码 rdt.py 第 147 行](/Users/roya/Desktop/计网实验/rdt.py:147)

```python
while True:
    seq, flight = next(iter(pending.items()))

    now = time.monotonic()

    if flight.deadline > now:
        break

    if flight.attempts == MAX_ATTEMPTS:
        raise TransferError(
            f'DATA {seq} unconfirmed after '
            f'{MAX_ATTEMPTS} attempts'
        )

    sock.send(flight.datagram)

    flight.deadline = now + RTO

    flight.attempts += 1

    pending.move_to_end(seq)

    retransmissions += 1
```

### 第一步，找到最早到期的数据包

```python
seq, flight = next(iter(pending.items()))
```

`pending` 使用 `OrderedDict` 有序字典。

由于所有数据包采用相同的 300 ms 超时时间，最近发送时间越早的报文，其超时时刻也越早。

因此程序只需要检查队头元素，避免每次遍历全部未确认分片。

### 第二步，判断是否超时

```python
if flight.deadline > now:
    break
```

假设：

```text
当前时间 = 1.250 秒
超时时刻 = 1.300 秒
```

剩余 50 ms，程序继续等待。

如果：

```text
当前时间 = 1.350 秒
超时时刻 = 1.300 秒
```

说明已经超时，需要重传。

### 第三步，判断是否超过重试上限

```python
if flight.attempts == MAX_ATTEMPTS:
    raise TransferError(...)
```

防止网络完全中断时程序无限重传。

### 第四步，重发缺失分片

```python
sock.send(flight.datagram)
```

直接使用之前保存的完整数据包重新发送。

### 第五步，更新计时器

```python
flight.deadline = now + RTO
flight.attempts += 1
pending.move_to_end(seq)
```

重传后，该数据包重新获得 300 ms 的等待时间，因此需要移到有序字典末尾。

### 本实验采用什么重传协议？

本实验采用的是**选择重传（Selective Repeat，SR）思路，并结合累计确认机制**。

假设发送端连续发送 5 个分片。

```text
发送序号     0     1     2     3     4
到达情况     ✓     ✓     ×     ✓     ✓
```

序号 2 丢失，其余分片的单包 ACK 均已返回。

本实验只需要重传：

```text
DATA 2
```

已经收到并确认的 `DATA 3` 和 `DATA 4` 会保留在接收缓存中。

| 比较项目 | Go-Back-N | 本实验的选择重传 |
|---|---|---|
| 乱序分片 | 通常丢弃 | 缓存 |
| 确认方式 | 累计确认 | 单包确认与累计确认 |
| 重传范围 | 从缺失处分批重发 | 重发超时未确认的分片 |
| 接收端实现 | 较简单 | 需要维护乱序缓存 |

---

## 4.6 ACK 确认与窗口滑动（核心代码）

[查看源码 rdt.py 第 160 行](/Users/roya/Desktop/计网实验/rdt.py:160)

```python
sock.settimeout(
    max(flight.deadline - time.monotonic(), 0.000001)
)

try:
    packet = decode(sock.recv(65535))
except TimeoutError:
    continue
```

这里设置的等待时间，等于最早到期分片距离超时还剩下的时间。

如果提前收到 ACK，就立即处理 ACK。如果到达超时时刻，程序回到外层循环检查重传。

接下来是 ACK 的核心处理逻辑。

```python
ack_seq, ack_base, advertised, ack_generation = \
    ACK_FIELDS.unpack(packet[2])

if ack_base > next_seq or advertised > min(
    MAX_WINDOW, total - ack_base
):
    continue

if ack_generation > generation and ack_base >= base:

    for seq in range(base, ack_base):
        pending.pop(seq, None)

    base, credit, generation = (
        ack_base, advertised, ack_generation
    )

pending.pop(ack_seq, None)
```

### ① 解析 ACK

```python
ACK_FIELDS.unpack(packet[2])
```

从报文中取出单包确认号、累计确认边界、接收窗口和 ACK 版本。

### ② 判断 ACK 是否有效

```python
if ack_base > next_seq:
```

接收端的累计确认边界不能超过发送端已经发送到的位置。

### ③ 判断 ACK 是否为最新状态

```python
if ack_generation > generation and ack_base >= base:
```

UDP 报文可能乱序到达，ACK 同样可能乱序。

假设接收端依次产生以下两个 ACK。

| ACK | 版本号 | 通告窗口 |
|---|---:|---:|
| ACK A | 10 | 2 |
| ACK B | 11 | 8 |

如果 ACK B 先到，ACK A 后到，发送端已经知道接收窗口恢复为 8。

此时通过版本号判断，可以避免旧的 ACK A 把窗口重新修改为 2。

### ④ 累计确认

```python
for seq in range(base, ack_base):
    pending.pop(seq, None)
```

例如：

```text
原 base = 2
新 ack_base = 5
```

表示序号 2、3、4 都已被接收端按序交付，可以清除它们的重传记录。

### ⑤ 滑动发送窗口

```python
base, credit, generation = (
    ack_base, advertised, ack_generation
)
```

更新窗口左边界、接收窗口和版本号。

```text
滑动前

序号   0  1  2  3  4  5  6  7  8
             └─────────┘
             发送窗口

收到新的累计确认后

序号   0  1  2  3  4  5  6  7  8
                      └─────────┘
                      新发送窗口
```

### ⑥ 单包确认

```python
pending.pop(ack_seq, None)
```

这一句非常重要，它实现了选择确认。

即使前面有分片丢失，后面已经到达的分片仍然可以独立得到确认，发送端清除对应的重传记录。

---

# 五、核心机制二：接收窗口与流量控制

对应代码为 [ReceiveWindow 类](/Users/roya/Desktop/计网实验/rdt.py:204)。

## 5.1 接收端的数据结构

```python
class ReceiveWindow:
    def __init__(self, output, size, capacity):
        self.output = output
        self.size = size
        self.total = segment_count(size)
        self.capacity = capacity

        self.base = self.written = self.generation = 0

        self.buffer = {}

        self.duplicates = 0
        self.out_of_order = 0
        self.outside_window = 0
```

主要变量如下。

| 变量 | 含义 |
|---|---|
| `output` | 接收端写入的临时文件 |
| `size` | 文件总字节数 |
| `total` | 文件总分片数 |
| `capacity` | 接收缓存最大容量 |
| `base` | 下一个期望写入的分片序号 |
| `written` | 已写入文件的字节数 |
| `buffer` | 保存乱序数据的字典 |
| `duplicates` | 重复分片数量 |
| `out_of_order` | 乱序分片数量 |
| `outside_window` | 超出接收范围的分片数量 |

例如：

```python
self.base = 2

self.buffer = {
    3: data3,
    4: data4,
    5: data5
}
```

说明序号 0、1 已经写入文件，序号 2 暂时缺失，而 3、4、5 已经提前收到。

## 5.2 计算接收窗口大小（核心代码）

[查看源码 rdt.py 第 217 行](/Users/roya/Desktop/计网实验/rdt.py:217)

```python
@property
def credit(self):
    return min(
        self.capacity - len(self.buffer),
        self.total - self.base
    )
```

第一部分：

```python
self.capacity - len(self.buffer)
```

表示剩余的接收缓存容量。

第二部分：

```python
self.total - self.base
```

表示还没有按序交付的分片数。

程序从两者中取较小值作为通告窗口。

假设接收缓冲容量为 8 包，文件剩余数据足够多。

| 缓存中已有分片 | 当前通告窗口 |
|---:|---:|
| 0 | 8 |
| 1 | 7 |
| 3 | 5 |
| 5 | 3 |
| 7 | 1 |

接收缓存占用越多，接收端通告的窗口越小，发送端能够继续发送的新数据也越受限制。

这就实现了动态接收窗口调整。

## 5.3 处理乱序和重复分片

[查看源码 rdt.py 第 221 行](/Users/roya/Desktop/计网实验/rdt.py:221)

```python
def accept(self, body):
    seq, = NUMBER.unpack_from(body)
    payload = body[NUMBER.size:]

    confirmed = NO_SEQ

    if seq < self.total and len(payload) == segment_size(
        self.size, seq
    ):
        if seq < self.base or seq in self.buffer:
            self.duplicates += 1
            confirmed = seq

        elif seq < self.base + self.capacity:

            if seq != self.base:
                self.out_of_order += 1

            self.buffer[seq] = payload
            confirmed = seq

            while self.base in self.buffer:
                self.written += self.output.write(
                    self.buffer.pop(self.base)
                )
                self.base += 1

        else:
            self.outside_window += 1
```

### 情况一，收到重复分片

```python
if seq < self.base or seq in self.buffer:
```

这里有两种可能。

- `seq < self.base`，数据之前已经写入文件。
- `seq in self.buffer`，数据已经保存在乱序缓存中。

程序执行：

```python
self.duplicates += 1
confirmed = seq
```

记录重复次数，并重新确认该分片。

这样即使 ACK 在传输途中丢失，导致发送端重复发送数据，接收文件也不会出现重复内容。

### 情况二，收到允许范围内的新分片

```python
elif seq < self.base + self.capacity:
```

判断当前分片是否位于接收窗口内。

```python
self.buffer[seq] = payload
```

根据序列号保存分片。

字典的优势在于可以直接通过序列号找到对应的数据。

### 情况三，按序写入文件

```python
while self.base in self.buffer:
    self.written += self.output.write(
        self.buffer.pop(self.base)
    )
    self.base += 1
```

**这是保证文件数据最终顺序正确的核心代码。**

假设一共传输 5 个数据包，实际到达顺序为：

```text
0 → 2 → 3 → 1 → 4
```

接收端的处理过程如下。

| 到达分片 | 处理后的缓存 | 已经写入文件 | base |
|---|---|---|---:|
| DATA 0 | 空 | 0 | 1 |
| DATA 2 | 2 | 0 | 1 |
| DATA 3 | 2、3 | 0 | 1 |
| DATA 1 | 空 | 0、1、2、3 | 4 |
| DATA 4 | 空 | 0、1、2、3、4 | 5 |

当 DATA 1 到达时，程序发现 DATA 1、2、3 已经连续，因此一次性全部写入。

最终文件顺序正确。

## 5.4 实际实验中的流量控制过程

本次正确性测试专门设置了一个首包丢失场景。

```text
发送窗口 = 32 包
接收缓冲 = 8 包
故障规则 = 丢弃第一个 DATA 0
```

整个过程如下。

```mermaid
flowchart TD
    A["发送端准备发送<br/>发送窗口 32，接收窗口 8"]
    B["发送 DATA 0～7"]
    C["DATA 0 被转发器丢弃"]
    D["接收端缓存 DATA 1～7"]
    E["接收窗口从 8 缩小到 1"]
    F["发送端暂停发送新分片"]
    G["等待 300 ms 后重传 DATA 0"]
    H["接收端按序写入 DATA 0～7"]
    I["接收窗口恢复到 8"]
    J["发送端继续发送"]

    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

这里有一个容易产生疑问的地方。

**为什么接收窗口还有 1 个位置，发送端却不能继续发送 DATA 8？**

回到发送端的判断条件：

```python
while next_seq < min(
    total,
    base + send_window,
    base + credit
):
```

此时：

```text
next_seq = 8
base = 0
send_window = 32
credit = 1
total = 25
```

代入得到：

```python
8 < min(25, 32, 1)
```

结果为：

```python
8 < 1
```

条件不成立，因此发送端暂停发送新分片。

但已经发送过的 DATA 0 仍然保存在 `pending` 中，拥有独立的超时计时器，可以正常重传。

当 DATA 0 到达后，接收端顺序写入全部八个分片：

```text
base = 8
credit = 8
next_seq = 8
```

此时：

```python
8 < min(25, 40, 16)
```

条件成立，发送端可以继续发送 DATA 8～15。

本次实验的实际测试记录如下。

| 测试指标 | 实测结果 |
|---|---:|
| 发送窗口 | 32 包 |
| 接收缓冲 | 8 包 |
| 人为丢包 | 1 个 |
| 乱序分片 | 7 个 |
| 最小通告窗口 | 1 包 |
| 窗口恢复次数 | 1 次 |
| 数据重传 | 1 次 |
| 超出接收窗口的分片 | 0 个 |
| MD5 校验 | 通过 |

[查看原始正确性测试数据](/Users/roya/Desktop/计网实验/results/correctness.csv:4)

这个场景同时验证了选择重传、滑动窗口、接收窗口调整和按序交付四个机制。

---

# 六、relay.py——弱网环境模拟

课件中要求测试不同网络延迟和丢包率下的传输性能。

由于本机回环通信通常延迟很低、丢包较少，本实验通过自己编写的 UDP 转发器模拟受限链路。

## 6.1 文件结构

| 代码位置 | 函数或类 | 功能 |
|---|---|---|
| 第 23–41 行 | `nonnegative()`、`fault_rule()` | 参数和故障规则解析 |
| 第 44–62 行 | `Faults` | 指定报文的丢失、重复和延迟 |
| 第 65–108 行 | `Direction` | 单向链路模拟 |
| 第 111–181 行 | `relay()` | 双向转发和时间调度 |
| 第 183–205 行 | `main()` | 命令行入口 |

## 6.2 弱网转发整体流程

![弱网转发过程](/Users/roya/Desktop/计网实验/results/udp-weak-network-relay-flowchart.png)

每一个经过转发器的报文，都需要经历队列检查、带宽限制、丢包判断和延迟转发。

其中最核心的函数为 [Direction.enqueue()](/Users/roya/Desktop/计网实验/relay.py:78)。

## 6.3 初始化网络参数

```python
class Direction:
    def __init__(self, args, seed):
        self.bitrate = round(args.rate_mbps * 10 ** 6)
        self.delay_ns = round(args.delay_ms * 10 ** 6)
        self.loss = args.loss_pct / 100
        self.capacity = args.queue
        self.random = random.Random(seed)
        self.queue = deque()
```

假设执行：

```bash
python3 relay.py \
  --port 5000 \
  --server-port 5001 \
  --rate-mbps 10 \
  --delay-ms 20 \
  --loss-pct 5 \
  --queue 128 \
  --seed 7
```

程序内部会得到：

| 参数 | 程序内部数值 |
|---|---:|
| `bitrate` | 10000000 bit/s |
| `delay_ns` | 20000000 ns |
| `loss` | 0.05 |
| `capacity` | 128 |
| `seed` | 7 |

其中延迟统一转换为纳秒，丢包率转换为 0 到 1 之间的概率。

## 6.4 如何模拟 10 Mbps 带宽？（重点）

[查看源码 relay.py 第 87 行](/Users/roya/Desktop/计网实验/relay.py:87)

```python
wire_bytes = len(datagram) + IPV4_UDP_BYTES

serial_ns = (
    wire_bytes * 8 * NS_PER_SECOND
    + self.bitrate - 1
) // self.bitrate

finishes = (
    self.queue[-1] if self.queue else now
) + serial_ns

self.queue.append(finishes)
```

### ① 计算报文总长度

```python
wire_bytes = len(datagram) + IPV4_UDP_BYTES
```

其中：

```python
IPV4_UDP_BYTES = 28
```

包括 20 字节 IPv4 首部和 8 字节 UDP 首部。

一个满载 DATA 报文的模拟网络层总大小为 1245 字节。

### ② 计算报文发送耗时

带宽限制的基本公式为：

\[
T_{send}=\frac{L\times8}{B}
\]

其中：

- \(L\) 是报文字节数。
- \(B\) 是链路带宽，单位为 bit/s。
- \(T_{send}\) 是发送耗时，单位为秒。

代入本实验参数：

\[
T_{send}=\frac{1245\times8}{10^7}
=0.000996\text{ s}
\]

即一个满载 DATA 报文需要约 **0.996 ms** 才能发送完毕。

代码中的：

```python
+ self.bitrate - 1
```

配合整数除法 `//`，用于向上取整到纳秒。

### ③ 计算排队后的完成时刻

```python
finishes = (
    self.queue[-1] if self.queue else now
) + serial_ns
```

如果队列为空，数据包可以立即开始发送。

如果队列已有其他报文，就要等待前一个报文发送完成。

假设三个满载 DATA 在同一时刻到达。

| 报文 | 开始发送 | 完成发送 |
|---|---:|---:|
| DATA 0 | 0 ms | 0.996 ms |
| DATA 1 | 0.996 ms | 1.992 ms |
| DATA 2 | 1.992 ms | 2.988 ms |

正是通过这种方式，程序模拟了有限带宽下的数据包串行发送过程。

## 6.5 如何模拟队列满丢包？

```python
while self.queue and self.queue[0] <= now:
    self.queue.popleft()

if len(self.queue) >= self.capacity:
    stats['queue_drops'] += 1
    return ()
```

第一段循环移除已经发送完成的报文。

第二段判断发送队列是否达到最大容量。

本实验队列大小为 128 包。

```text
发送队列

[1][2][3] ... [126][127][128]  ← 新报文到达

队列已满，新报文被丢弃
```

这也是本次实验中发送窗口过大后吞吐量下降的重要原因。

发送窗口为 512 包时，发送端可能短时间内集中发送大量数据，而转发器每个方向的发送队列只能容纳 128 包。

## 6.6 如何模拟随机丢包？

[查看源码 relay.py 第 97 行](/Users/roya/Desktop/计网实验/relay.py:97)

```python
if self.random.random() < self.loss:
    stats['random_drops'] += 1
    return ()
```

当丢包率设置为 5% 时：

```python
self.loss = 0.05
```

每收到一个成功入队且未被故障规则丢弃的报文，程序生成一个位于 `[0, 1)` 的随机数。

| 随机数 | 是否小于 0.05 | 处理结果 |
|---:|---|---|
| 0.82 | 否 | 转发 |
| 0.03 | 是 | 丢弃 |
| 0.64 | 否 | 转发 |
| 0.01 | 是 | 丢弃 |
| 0.56 | 否 | 转发 |

大量报文经过转发器后，随机丢包比例会趋近设定概率。

### 为什么随机丢包和队列丢包要分开统计？

因为二者产生的原因不同。

| 类型 | 产生原因 | 对应变量 |
|---|---|---|
| 随机丢包 | 按设定概率模拟链路丢失 | `random_drops` |
| 队列丢包 | 到达报文超过队列容纳能力 | `queue_drops` |
| 指定丢包 | 正确性测试主动注入故障 | `fault_drops` |

因此，即使实验设置的随机丢包率只有 0.1%，也可能由于发送窗口太大而产生大量队列丢包。

## 6.7 如何模拟网络延迟？

```python
arrival = finishes + self.delay_ns
```

假设：

```text
报文发送完成时刻 = 0.996 ms
单向传播延迟     = 20 ms

预计到达时刻     = 20.996 ms
```

所有等待转发的报文都被放入一个最小堆。

```python
heapq.heappush(
    scheduled,
    (arrival, next(order), output, destination, datagram)
)
```

主循环不断检查最早到达的报文。

```python
while scheduled and scheduled[0][0] <= now:

    due, _, output, destination, datagram = \
        heapq.heappop(scheduled)

    output.sendto(datagram, destination)
```

只有到达预计转发时刻，程序才真正调用 `sendto()`。

这样可以同时管理大量等待传播的报文，并避免给每个数据包单独执行一次阻塞式等待。

---

# 七、bench.py——自动化实验与性能测试

`bench.py` 相当于整个实验的管理程序。

它负责将前面的可靠传输协议和弱网模拟器组合起来，完成批量测试。

## 7.1 文件结构

| 代码位置 | 函数 | 功能 |
|---|---|---|
| 第 25–43 行 | 全局参数 | 定义测试参数和 CSV 字段 |
| 第 47–53 行 | `Scenario` | 保存单次实验配置 |
| 第 74–89 行 | `start_service()` | 启动接收端和转发器 |
| 第 100–109 行 | `md5()` | 文件完整性校验 |
| 第 112–115 行 | `make_input()` | 生成测试文件 |
| 第 128–194 行 | `run_trial()` | 执行一次完整实验 |
| 第 216–252 行 | `selftest()` | 正确性测试 |
| 第 263–286 行 | `example()` | 10 MiB 文件传输演示 |
| 第 313–348 行 | `matrix()` | 批量性能测试 |
| 第 351–391 行 | `summarize()` | 数据统计和窗口推荐 |
| 第 394–437 行 | `plot()` | 绘制吞吐量曲线 |

## 7.2 测试文件是怎样生成的？

[查看源码 bench.py 第 112 行](/Users/roya/Desktop/计网实验/bench.py:112)

```python
def make_input(directory, size):

    path = directory / f'input-{size}.bin'

    path.write_bytes(
        hashlib.shake_256(
            b'UDP reliable transfer lab v1'
        ).digest(size)
    )

    return path, md5(path)
```

这段代码使用 SHAKE-256，根据固定输入生成指定长度的二进制数据。

```python
b'UDP reliable transfer lab v1'
```

是固定的输入内容。

```python
.digest(size)
```

生成指定字节数的数据。

采用这种方式可以保证相同大小的测试文件具有相同内容，方便重复实验和校验。

本实验使用两种文件大小。

| 文件大小 | 用途 |
|---|---|
| 10 MiB | 课件要求的大文件传输演示 |
| 2 MiB | 216 次批量性能测试 |

---

## 7.3 一次完整实验怎样自动运行？

[查看源码 bench.py 第 128 行](/Users/roya/Desktop/计网实验/bench.py:128)

核心函数是 `run_trial()`。

![实验过程](/Users/roya/Desktop/计网实验/results/udp-experiment-workflow.png)

### 第一步，启动接收端

```python
receiver, port = start_service(
    'rdt.py',
    'recv',
    '--port', 0,
    '--output', output,
    '--window', scenario.receive_window
)
```

相当于自动执行接收端命令。

这里的端口设置为 0，让操作系统分配可用端口，方便多个实验并行运行。

### 第二步，启动弱网转发器

```python
emulator, port = start_service(
    'relay.py',
    '--port', 0,
    '--server-port', port,
    '--rate-mbps', RATE_MBPS,
    '--delay-ms', scenario.delay_ms,
    '--loss-pct', scenario.loss_pct,
    '--queue', QUEUE_PACKETS,
    '--seed', scenario.seed,
    *fault_args,
)
```

把接收端端口传递给转发器。

同时传入本次实验的网络延迟、丢包率、带宽和随机种子。

### 第三步，启动发送端

```python
sender = subprocess.run(
    command(
        'rdt.py',
        'send',
        '--port', port,
        '--file', source,
        '--window', scenario.send_window
    ),
    text=True,
    capture_output=True,
    timeout=240,
)
```

此时 `port` 已经变成转发器的监听端口，因此发送端会将数据发送给转发器。

至此，三个进程自动组成完整拓扑。

### 第四步，校验文件完整性

```python
row['received_md5'] = md5(output)

if row['received_md5'] != source_md5:
    raise BenchError(
        'source and received MD5 differ'
    )
```

分别计算源文件和接收文件的 MD5，判断文件内容是否一致。

本次实验 10 MiB 演示文件的实际校验值为：

```text
发送文件：
6f9872b75dd5e4878461e4bab5b2076e

接收文件：
6f9872b75dd5e4878461e4bab5b2076e
```

另通过 `cmp` 逐字节比较，确认收发文件内容一致。

---

## 7.4 如何进行 216 次性能测试？

[查看源码 bench.py 第 25 行](/Users/roya/Desktop/计网实验/bench.py:25)

```python
DELAYS = (5, 20, 50)

LOSSES = (0.1, 1.0, 5.0)

WINDOWS = (4, 8, 16, 32, 64, 128, 256, 512)

SEEDS = (7, 23, 97)

RATE_MBPS = 10

QUEUE_PACKETS = 128
```

这里定义了所有性能测试参数。

### 生成实验参数组合

```python
scenarios = [
    Scenario('matrix', delay, loss, window, seed=seed)

    for delay in DELAYS
    for loss in LOSSES
    for window in WINDOWS
    for seed in SEEDS
]
```

这是 Python 的列表推导式，等价于四层循环。

```python
for delay in DELAYS:
    for loss in LOSSES:
        for window in WINDOWS:
            for seed in SEEDS:
                # 执行一种参数组合
```

因此总实验次数为：

\[
3\times3\times8\times3=216
\]

| 实验参数 | 数量 |
|---|---:|
| 单向延迟 | 3 |
| 随机丢包率 | 3 |
| 发送窗口 | 8 |
| 重复次数 | 3 |
| 总测试次数 | **216** |

### 为什么需要三个随机种子？

因为随机丢包的位置会影响最终传输时间。

同样是 5% 丢包率，丢失一个关键的窗口左边界分片和丢失其他分片，可能产生不同的等待时间。

本实验使用三个固定种子运行三次，计算平均吞吐量和样本标准差，用于观察结果的波动。

---

## 7.5 有效吞吐量怎样计算？

[查看源码 bench.py 第 189 行](/Users/roya/Desktop/计网实验/bench.py:189)

```python
if not row['error']:

    row['status'] = 'ok'

    if size and not direct:

        goodput = (
            size * 8
            / row['data_seconds']
            / 10 ** 6
        )

        row.update(
            goodput_mbps=goodput,
            gap_mbps=RATE_MBPS - goodput
        )
```

使用公式：

\[
有效吞吐量=\frac{文件大小（字节）\times8}
{数据阶段耗时（秒）\times10^6}
\]

本次保留收发文件的 10 MiB 演示数据为：

| 参数 | 实测值 |
|---|---:|
| 文件大小 | 10,485,760 字节 |
| 带宽 | 10 Mbps |
| 单向延迟 | 20 ms |
| 每方向随机丢包率 | 5% |
| 发送窗口 | 256 包 |
| 数据传输时间 | 17.43 s |
| 数据重传次数 | 3603 次 |
| 有效吞吐量 | 4.81 Mbps |
| 与链路带宽的差距 | 5.19 Mbps |

代入公式：

\[
\frac{10485760\times8}{17.433853\times10^6}
\approx4.81\text{ Mbps}
\]

带宽利用率约为：

\[
\frac{4.81}{10}\times100\%=48.1\%
\]

这里的有效吞吐量只统计成功交付的原文件内容。传输协议首部、重传、超时等待以及排队延迟都会影响最终结果。

[查看本次演示原始数据](/Users/roya/Desktop/计网实验/results/demo/example.csv)

---

## 7.6 如何选择推荐窗口？

[查看源码 bench.py 第 383 行](/Users/roya/Desktop/计网实验/bench.py:383)

```python
eligible = [
    item for item in curve
    if item['failed_runs'] == 0
]

if eligible:

    best = max(
        item['mean_goodput_mbps']
        for item in eligible
    )

    next(
        item for item in eligible
        if item['mean_goodput_mbps'] >= 0.95 * best
    )['recommended'] = True
```

代码分为三步。

### 第一步，筛选成功的窗口

```python
if item['failed_runs'] == 0
```

要求该窗口对应的三次传输全部成功。

### 第二步，找出最高平均吞吐量

```python
best = max(...)
```

在相同延迟、相同丢包率的条件下，找出平均吞吐量最高的窗口。

### 第三步，选取达到最高值 95% 的最小窗口

```python
item['mean_goodput_mbps'] >= 0.95 * best
```

由于 `eligible` 已按窗口从小到大排列，`next()` 返回第一个满足条件的窗口。

例如，在 20 ms、0.1% 丢包条件下。

```text
最高平均吞吐量 = 8.35 Mbps

95% 阈值 = 8.35 × 0.95
         = 7.9325 Mbps
```

128 包窗口的平均吞吐量达到 8.25 Mbps，已经超过阈值，因此推荐 128 包。

---

# 八、结合代码理解最终实验结果

## 8.1 实测吞吐量曲线

![UDP传输性能曲线](/Users/roya/Desktop/计网实验/results/goodput.png)

这张图来自 216 次实际性能测量。

- 横轴表示发送窗口大小。
- 纵轴表示平均有效吞吐量。
- 三张子图分别对应 5 ms、20 ms、50 ms 单向延迟。
- 三种颜色对应不同随机丢包率。
- 误差棒表示样本标准差。
- 空心圆表示推荐窗口。

## 8.2 为什么发送窗口越大，性能不一定越好？

结合现有代码，可以从三个方面解释。

### 第一，发送窗口太小，链路利用率低

对应 `rdt.py` 中的：

```python
while next_seq < min(total,
                     base + send_window,
                     base + credit):
```

发送窗口小时，发送端很快就达到发送上限，需要等待 ACK 返回才能继续发送。

### 第二，适当增大窗口，可以提高链路利用率

更多的数据包能够同时在网络中传输，减少等待确认造成的空闲时间。

### 第三，窗口过大，转发队列发生溢出

对应 `relay.py` 中的：

```python
if len(self.queue) >= self.capacity:
    stats['queue_drops'] += 1
    return ()
```

当数据集中到达，超过 128 包队列的容纳能力后，就会产生额外丢包。

丢包又触发 `rdt.py` 中的：

```python
sock.send(flight.datagram)
```

发送端必须等待超时并重新发送缺失的数据包，进而延长传输时间。

以 5 ms、0.1% 随机丢包条件为例。

| 发送窗口 | 平均吞吐量 | 平均重传次数 | 平均队列丢包 |
|---:|---:|---:|---:|
| 4 | 2.91 Mbps | 2.00 | 0 |
| **128** | **8.75 Mbps** | **2.33** | **0** |
| 256 | 7.90 Mbps | 531.33 | 528.33 |
| 512 | 6.47 Mbps | 1591.67 | 1589.67 |

![窗口大小对吞吐量和队列丢包的影响](/Users/roya/Desktop/计网实验/results/udp-window-throughput-queue-loss.png)

从 128 包增加到 512 包后，平均有效吞吐量下降了约 26.1%。

这组数据说明，在本实验的带宽和队列条件下，过大的发送窗口带来了额外的排队、丢包和重传开销。

还要注意，接收窗口解决的是接收端的处理能力问题。即使接收端有足够的 512 包缓存，中间转发器仍可能因为队列容量只有 128 包而发生拥塞。本实验实现了接收端流量控制，尚未实现 TCP 那样的动态拥塞控制算法。

---

# 九、实验要求与核心代码对应关系

如果你后续需要进行实验讲解或者课堂答辩，建议重点掌握以下代码。

| 实验要求 | 对应代码 | 关键实现 |
|---|---|---|
| UDP 通信 | [rdt.py:85](/Users/roya/Desktop/计网实验/rdt.py:85) | `SOCK_DGRAM` |
| 自定义协议 | [rdt.py:25](/Users/roya/Desktop/计网实验/rdt.py:25) | `struct.Struct()` |
| 建立传输会话 | [rdt.py:100](/Users/roya/Desktop/计网实验/rdt.py:100) | `exchange()` |
| SEQ 序列号 | [rdt.py:135](/Users/roya/Desktop/计网实验/rdt.py:135) | `NUMBER.pack(next_seq)` |
| 滑动窗口 | [rdt.py:130](/Users/roya/Desktop/计网实验/rdt.py:130) | `min()` 限制发送范围 |
| 超时重传 | [rdt.py:147](/Users/roya/Desktop/计网实验/rdt.py:147) | `deadline` 与 `RTO` |
| ACK 确认 | [rdt.py:167](/Users/roya/Desktop/计网实验/rdt.py:167) | 单包确认与累计确认 |
| 接收窗口调整 | [rdt.py:217](/Users/roya/Desktop/计网实验/rdt.py:217) | `credit` |
| 乱序缓存 | [rdt.py:221](/Users/roya/Desktop/计网实验/rdt.py:221) | `buffer` 字典 |
| 按序交付 | [rdt.py:234](/Users/roya/Desktop/计网实验/rdt.py:234) | `while self.base in self.buffer` |
| 文件完整性 | [bench.py:100](/Users/roya/Desktop/计网实验/bench.py:100) | MD5 校验 |
| 带宽模拟 | [relay.py:87](/Users/roya/Desktop/计网实验/relay.py:87) | 计算报文发送时间 |
| 丢包模拟 | [relay.py:97](/Users/roya/Desktop/计网实验/relay.py:97) | 随机概率判断 |
| 延迟模拟 | [relay.py:101](/Users/roya/Desktop/计网实验/relay.py:101) | 计算预计到达时刻 |
| 正确性测试 | [bench.py:216](/Users/roya/Desktop/计网实验/bench.py:216) | `selftest()` |
| 批量性能测试 | [bench.py:313](/Users/roya/Desktop/计网实验/bench.py:313) | `matrix()` |
| 吞吐量计算 | [bench.py:192](/Users/roya/Desktop/计网实验/bench.py:192) | `goodput` |
| 推荐窗口 | [bench.py:384](/Users/roya/Desktop/计网实验/bench.py:384) | 95% 阈值 |
| 性能曲线绘制 | [bench.py:394](/Users/roya/Desktop/计网实验/bench.py:394) | Matplotlib |

**整个实验最核心的四个函数是：**

1. **`send_data()`** —— 理解发送窗口如何滑动、ACK 如何处理、超时如何重传。
2. **`ReceiveWindow.accept()`** —— 理解乱序分片如何缓存、文件如何按序还原、接收窗口如何动态变化。
3. **`Direction.enqueue()`** —— 理解如何通过程序模拟有限带宽、网络延迟和丢包。
4. **`run_trial()`** —— 理解如何将三个独立进程组合成一次完整、可测量、可验证的网络实验。

掌握这四个函数，就可以从代码层面解释本次实验的大部分设计、运行过程和性能现象。
