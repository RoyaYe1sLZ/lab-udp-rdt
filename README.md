# 基于 UDP 的可靠数据传输

本实验在 macOS 上运行三个独立的 UDP 进程，对应课件拓扑中的 `h2（发送端）→ r1（转发器）→ h1（接收端）`。DATA 从 h2 发往 h1，ACK 沿反向路径返回。三个进程用回环地址通信，r1 在每个方向各模拟一次瓶颈链路。传输与测量使用 Python 3 标准库和 `md5sum`，系统只有 `md5` 时使用 `md5 -q`。绘图需要 Matplotlib。目录中的测量使用 macOS 26.7.3（arm64）和 Python 3.13.17。

## 复现

在本目录运行下列命令。矩阵每完成一次试验就写入一行，使用相同参数和输出路径再次运行可继续未完成的试次。当前结果的 `jobs` 列记录实际并行度，每个任务使用独立的进程、端口和模拟队列。

```sh
python3 bench.py selftest --output results/correctness.csv
caffeinate -i python3 bench.py matrix --jobs 6 --output results/matrix.csv
python3 bench.py example --window 256 --keep-files results/demo-rerun \
  --output results/demo-rerun/example.csv

python3 -m venv .venv
.venv/bin/python -m pip install 'matplotlib==3.11.2'
.venv/bin/python bench.py plot --csv results/matrix.csv \
  --summary results/summary.csv --output results/goodput.png
```

`matrix` 默认逐次测量。要以默认并行度复跑，省略 `--jobs 6`，并指定一个新的 CSV 路径。

`example` 的 `--keep-files` 接受一个尚不存在的目录。它保留发送端源文件、接收端输出和 MD5 清单。对已保存的演示文件可直接运行以下命令。

```sh
cd results/demo
md5sum -c checksums.md5
cmp input-10485760.bin received.bin
```

### 手动传输

准备一个待发送的 `input.bin`，确保 `received.bin` 路径可用。依次在三个终端中运行接收端、转发器和发送端。前两个命令打印 `ready` 后再运行下一条。

```sh
python3 rdt.py recv --port 5001 --output received.bin --window 512
python3 relay.py --port 5000 --server-port 5001 --rate-mbps 10 --delay-ms 20 --loss-pct 5 --seed 7
python3 rdt.py send --port 5000 --file input.bin --window 64
```

发送端打印 `sent` 后运行 `md5sum input.bin received.bin`，两份文件的摘要应一致。接收端保持短暂监听，便于补发可能丢失的 `FIN_ACK`。核对完成后在转发器终端按 `Ctrl+C`，可查看双向丢包和队列统计。

## 协议

所有报文使用网络字节序。公共首部包含 4 字节标记 `RDT1`、1 字节报文类型和 8 字节会话 ID。客户端和服务端每次处理一个文件。

| 报文 | 公共首部之后的字段 |
| --- | --- |
| `START` | 文件字节数，8 字节 |
| `START_ACK` | 初始接收窗口，4 字节 |
| `DATA` | 从 0 开始的分片 SEQ，4 字节，后接最多 1200 字节文件数据 |
| `ACK` | 单包确认、下一期望 SEQ、通告窗口，各 4 字节，随后是 8 字节 ACK 版本 |
| `FIN` / `FIN_ACK` | 仅公共首部 |

### 状态转换

| 端点和当前阶段 | 转换条件及下一阶段 |
| --- | --- |
| 发送端等待 `START_ACK` | 收到同一会话的 `START_ACK` 后，按初始接收窗口发送 DATA |
| 发送端传输数据 | ACK 推进发送窗口，分片超时则重传。所有分片获确认后发送 `FIN` |
| 发送端等待 `FIN_ACK` | 收到 `FIN_ACK` 后成功退出。控制报文或分片达到重试上限时返回失败 |
| 接收端等待 `START` | 记录会话和文件大小，打开临时文件，回复 `START_ACK` 并进入接收阶段 |
| 接收端接收数据 | 按序写入已连续到达的分片，发送包含最新接收窗口的 ACK。分片齐全且收到 `FIN` 后发布文件并回复 `FIN_ACK` |
| 接收端关闭等待 | 重复收到 `FIN` 时重发 `FIN_ACK`，等待期结束后退出。传输中途超时时清理临时文件 |

- **可靠性。** 接收端缓存乱序分片，将连续分片按序写入临时文件，并为重传的分片重新发送 ACK。发送端用累积确认推进窗口，用单包确认停止对应分片的计时器。数据和控制报文的超时均为 300 ms，每个报文最多发送 30 次。接收端收齐且核对长度后原子发布文件，目标路径已存在时返回错误。
- **流量控制。** 接收端通告 `min(缓冲容量 - 已缓存的乱序分片数, 剩余分片数)`。发送端以累计确认号作为左边界，对新分片使用 `min(配置发送窗口, 最新通告窗口)`。已经发送但尚未确认的分片继续参与超时重传，使接收端有机会填补缺口并释放缓存。
- **弱网模型。** 转发器对 DATA、ACK 和控制报文使用相同的双向链路模型。每方向独立设置 10 Mbps、128 包队列及随机数流。每包按 UDP 载荷加 28 字节的 IPv4/UDP 首部计入串行化时间。通过队列的包即使随后被随机丢弃，也占用串行化时间。已完成串行化的包进入传播阶段，释放队列位置。

## 结果文件

| 文件 | 内容 |
| --- | --- |
| `results/correctness.csv` | 无损、空文件、末包长度、接收流控以及确定性丢包、重复和乱序检查 |
| `results/demo/` | 10 MiB 演示的两个原文件、MD5 清单和同一试次的吞吐量记录 |
| `results/example.csv` | 首次 10 MiB 示例的原始计时、两个 MD5、有效吞吐量及与 10 Mbps 的差距 |
| `results/matrix.csv` | 2 MiB 文件的 216 次实测。单向延迟为 5 / 20 / 50 ms，丢包率为 0.1 / 1 / 5%，窗口为 4 / 8 / 16 / 32 / 64 / 128 / 256 / 512 包，种子为 7 / 23 / 97 |
| `results/summary.csv` | 各参数组合的成功次数、平均吞吐量、样本标准差、平均重传与队列丢包，以及推荐窗口 |
| `results/goodput.png` | 三种延迟的窗口吞吐量曲线。空心圆圈标出推荐窗口 |

有效吞吐量以成功送达的文件字节为分子，分母是从首次发送 DATA 到全部数据获得确认的时间。统计只纳入完成了 FIN 握手且 MD5 一致的结果。每种网络条件在三次都成功的窗口中，选择平均吞吐量至少达到该条件最高均值 95% 的最小窗口。

分析时可以用约 `2 × 单向延迟` 估算无排队的 RTT，再用 `10 Mbps × RTT ÷ (8 × 1200)` 估算填满链路所需的窗口包数，对应约 11、42 和 105 包。曲线还受协议开销、重传等待和队列溢出影响。补测 512 包时沿用前七个窗口的文件、随机种子、512 包接收缓冲、128 包链路队列和 6 路并行设置。CSV 的 `mean_send_lag_ms` 和 `max_send_lag_ms` 记录转发器相对计划交付时间的调度滞后。
