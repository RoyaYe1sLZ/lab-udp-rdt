# 基于UDP的可靠数据传输

**GitHub 仓库**　[https://github.com/RoyaYe1sLZ/lab-udp-rdt](https://github.com/RoyaYe1sLZ/lab-udp-rdt)

**姓名、学号**　李卓 202628016029023  
**团队成员与分工**　一人成队

## 目录

- [1. 实验设计](#1-实验设计)
- [2. 代码实现](#2-代码实现)
  - [2.1 建立会话与结束传输](#21-建立会话与结束传输)
  - [2.2 发送窗口、确认与重传](#22-发送窗口确认与重传)
  - [2.3 乱序接收与流量控制](#23-乱序接收与流量控制)
  - [2.4 模拟限速、延迟与丢包](#24-模拟限速延迟与丢包)
  - [2.5 自动测试与吞吐量统计](#25-自动测试与吞吐量统计)
- [3. 实验过程与结果](#3-实验过程与结果)
  - [3.1 短文件与故障注入](#31-短文件与故障注入)
  - [3.2 在 20 ms、5% 丢包的链路上传文件](#32-在-20-ms5-丢包的链路上传文件)
  - [3.3 测量各档窗口的有效吞吐量](#33-测量各档窗口的有效吞吐量)
- [4. 结果分析](#4-结果分析)
  - [4.1 窗口增加后为什么会变慢](#41-窗口增加后为什么会变慢)
  - [4.2 延迟、丢包率与窗口选择](#42-延迟丢包率与窗口选择)
- [5. 网页演示](#5-网页演示)
- [6. 结论](#6-结论)
- [附录 复现命令](#附录-复现命令)

## 1. 实验设计

本实验主要验证两件事：一是在存在丢包、重复和乱序的链路条件下，基于 UDP 能否把文件完整还原；二是在保证文件正确送达的前提下，调大发送窗口能把有效吞吐量提高多少。

实验环境为 macOS 26.7.3（arm64）和 Python 3.13.17。发送端 h2、转发器 r1 和接收端 h1 是三个独立进程，通过 `127.0.0.1` 通信（见图 1）。手动运行时，h2 向 r1 的 UDP 5000 端口发送，r1 模拟排队、丢包和延迟后转给监听 UDP 5001 端口的 h1。ACK 也经过 r1，所以同样受到延迟和丢包的影响。性能测试沿用这个拓扑，每个试次使用独立的端口和转发队列。

![DATA 从 h2 经 r1 发往 h1，ACK 沿反方向返回](./results/udp-topology-diagram.png)

*图 1　h2 和 h1 通过本机回环通信，正反两个方向都经过 r1。*

## 2. 代码实现

收发协议写在 `rdt.py`，两个方向的弱网链路由 `relay.py` 模拟，`bench.py` 负责启动进程、校验文件、记录数据和绘图。图 2 给出了以 `START` 开始、以 `FIN_ACK` 结束的一次传输。

![UDP 可靠传输的会话建立、分片发送、ACK 确认、超时重传和结束流程](./results/udp-reliable-transfer-flowchart.png)

*图 2　发送端建立会话后按窗口发送分片，收齐确认后再结束传输。*

### 2.1 建立会话与结束传输

`rdt.py` 用 `struct.Struct` 定义首部和各报文字段（见代码 1）。格式串开头的 `!` 表示网络字节序。

**代码 1　定义报文格式**

```python
# 统一首部包含协议标记、类型和会话编号。
HEADER = struct.Struct('!4sBQ')
FILE_SIZE = struct.Struct('!Q')
NUMBER = struct.Struct('!I')
# 按顺序编码确认序号、累计确认边界、窗口和版本号。
ACK_FIELDS = struct.Struct('!IIIQ')
MAGIC = b'RDT1'
```

`HEADER` 中的 `4s`、`B` 和 `Q` 分别占 4、1 和 8 字节，对应协议标记 `RDT1`、报文类型和会话 ID，合计 13 字节。`START` 用 `FILE_SIZE` 发送文件总长度，`START_ACK` 用 `NUMBER` 返回初始窗口。`DATA` 也用 `NUMBER` 存序号，后面是 1 至 1200 字节的文件内容。`ACK_FIELDS` 由三个 32 位整数和一个 64 位整数组成，报文体共 20 字节。`decode()` 检查协议标记、报文类型和报文体长度。接收端建立会话后，用源地址和会话 ID 识别当前传输。

`exchange()` 的完整实现见代码 2。发送端用同一个函数完成 `START / START_ACK` 和 `FIN / FIN_ACK` 的交换。

**代码 2　控制报文的确认与重试**

```python
def exchange(sock, session, request, reply, body=b''):
    datagram = encode(request, session, body)
    # 未收到预期回复时，在尝试上限内重发。
    for attempt in range(1, MAX_ATTEMPTS + 1):
        sock.send(datagram)
        deadline = time.monotonic() + RTO
        while (remaining := deadline - time.monotonic()) > 0:
            # 只等待本轮剩余时间。
            sock.settimeout(remaining)
            try:
                packet = decode(sock.recv(65535))
            except TimeoutError:
                break
            # 回复类型和会话编号都匹配才算成功。
            if packet and packet[:2] == (reply, session):
                return packet[2], attempt - 1
    raise TransferError(f'{reply.name} missing after {MAX_ATTEMPTS} attempts')
```

每轮发送后只等到 `deadline`。例如，等待 `FIN_ACK` 时可能收到一个迟到的数据 `ACK`。它的类型与 `reply` 不匹配，循环会继续等待，下一次 `recv()` 只用这一轮剩余的时间。等满 300 ms 后重发，同一控制报文最多发送 30 次。`attempt - 1` 是重传次数，在第一次发送成功时记为 0。

发送端等所有数据分片确认后才发 `FIN`。在这之前，接收端一直写入与目标文件同目录的 `.part` 文件。`receive_file()` 首次处理有效 `FIN` 时发布文件的过程见代码 3。

**代码 3　校验长度并发布接收文件**

```python
# 关闭临时文件并核对写入长度。
output.close()
if window.written != window.size:
    raise TransferError('received size does not match START')
# 原子发布接收文件，避免覆盖已有的目标文件。
os.link(temp_path, args.output)
temp_path.unlink()
# 进入关闭等待，以便补回结束确认。
completed = True
deadline = time.monotonic() + RECEIVER_LINGER
```

接收端在 `window.base == window.total` 时才进入 `FIN` 分支，再用 `written` 和 `size` 核对实际写入长度。`os.link()` 把已写完的文件发布到目标路径，避免覆盖同名文件，然后移除临时路径。`completed` 让后续重复到达的 `FIN` 直接得到 `FIN_ACK`，等待时间为 `0.300 × 30 + 1 = 10` 秒。表 1 的 `FIN_ACK` 丢失场景检验了这条路径。 [协议源码](./rdt.py)

### 2.2 发送窗口、确认与重传

每个 `DATA` 先放 4 字节序列号，再放最多 1200 字节文件内容。`send_data()` 中，`base` 是发送端已经知道的累计确认边界，`next_seq` 是下一片尚未发送的序号，`credit` 是最近一次有效 ACK 通告的接收窗口。发送循环根据这些变量决定本轮能发到哪个序号（见代码 4）。

**代码 4　按收发窗口发送新分片**

```python
# 按文件剩余分片数和收发窗口的上界继续发送。
while next_seq < min(total, base + send_window, base + credit):
    expected = segment_size(size, next_seq)
    payload = source.read(expected)
    if len(payload) != expected:
        raise TransferError('input file shrank during transfer')
    # 加上序号并构造数据报文。
    datagram = encode(Kind.DATA, session, NUMBER.pack(next_seq) + payload)
    sent_at = time.monotonic()
    if start is None:
        start = sent_at
    sock.send(datagram)
    # 保存未确认报文和重传到期时刻。
    pending[next_seq] = InFlight(datagram, sent_at + RTO)
    next_seq += 1
# 记录接收窗口限制发送的情况。
if next_seq < min(total, base + send_window):
    credit_stalls += 1
```

`next_seq` 必须同时小于总分片数、`base + send_window` 和 `base + credit`。例如，发送窗口为 32 包、接收端初始通告为 8 包，第一批至多发送 8 包。退出循环后，如果按发送窗口和剩余分片数本来还能继续发，说明当轮受接收窗口限制，`credit_stalls` 加 1。每个发出的报文及其到期时刻都保存在 `pending`。`segment_size()` 会按总长度调整最后一片，2401 字节的文件就分成 `1200 + 1200 + 1` 字节。

接收端返回的 ACK 有四项。发送端验证 ACK 类型和会话 ID 后，再处理这四项（见代码 5）。

**代码 5　处理 ACK 并更新发送窗口**

```python
ack_seq, ack_base, advertised, ack_generation = ACK_FIELDS.unpack(packet[2])
# 忽略确认边界或窗口越界的报文。
if ack_base > next_seq or advertised > min(MAX_WINDOW, total - ack_base):
    continue
# 用较新的通告清理累计确认的分片，并更新窗口。
if ack_generation > generation and ack_base >= base:
    for seq in range(base, ack_base):
        pending.pop(seq, None)
    base, credit, generation = ack_base, advertised, ack_generation
# 单独清除本次确认的分片。
pending.pop(ack_seq, None)
```

`ack_seq` 单独确认一个分片，`ack_base` 表示小于该序号的分片都已按序交付，`advertised` 是接收端给出的窗口，`ack_generation` 用来判断窗口通告的新旧。`base` 和 `credit` 只用更新一代且累计边界未倒退的 ACK 来更新。假如 `DATA 0` 丢失，但 `DATA 2` 已经进入接收缓存，发送端可以凭 `ack_seq` 从 `pending` 移除 `DATA 2`，此时累计边界仍是 0。

每片的重传超时固定为 300 ms。`pending` 使用 `OrderedDict`，新发送的分片追加在末尾。到期时刻和最近发送时刻的顺序相同，所以队头的分片最先到期（见代码 6）。

**代码 6　超时重传并更新计时**

```python
while True:
    # 先检查最早到期的未确认分片。
    seq, flight = next(iter(pending.items()))
    now = time.monotonic()
    if flight.deadline > now:
        break
    if flight.attempts == MAX_ATTEMPTS:
        raise TransferError(f'DATA {seq} unconfirmed after {MAX_ATTEMPTS} attempts')
    # 重发到期分片，更新计时并移至队尾。
    sock.send(flight.datagram)
    flight.deadline = now + RTO
    flight.attempts += 1
    pending.move_to_end(seq)
    retransmissions += 1
```

队头到期后，发送端重发原报文，把到期时刻更新为 `now + RTO`，再用 `pending.move_to_end(seq)` 将它移到末尾。处理完所有到期分片后，`sock.settimeout()` 用队头的剩余时间设定下一次等待 ACK 的上限。通告窗口只限制新分片，所以窗口缩小时，已经发出的缺口分片仍能按时重传。同一分片最多发送 30 次，最后一次发送超时后仍无确认便报告失败。 [协议源码](./rdt.py)

### 2.3 乱序接收与流量控制

`ReceiveWindow` 用 `credit` 计算当前通告窗口，用 `accept()` 处理 DATA 并生成 ACK。接收缓存变化后，ACK 会携带重新计算的窗口（见代码 7）。

**代码 7　缓存乱序分片并生成 ACK**

```python
@property
def credit(self):
    # 通告窗口受剩余缓冲和剩余分片数限制。
    return min(self.capacity - len(self.buffer), self.total - self.base)

def accept(self, body):
    seq, = NUMBER.unpack_from(body)
    payload = body[NUMBER.size:]
    confirmed = NO_SEQ
    if seq < self.total and len(payload) == segment_size(self.size, seq):
        # 对重复分片补发确认。
        if seq < self.base or seq in self.buffer:
            self.duplicates += 1
            confirmed = seq
        elif seq < self.base + self.capacity:
            if seq != self.base:
                self.out_of_order += 1
            self.buffer[seq] = payload
            confirmed = seq
            # 从缺口开始，连续写出已经齐备的分片。
            while self.base in self.buffer:
                self.written += self.output.write(self.buffer.pop(self.base))
                self.base += 1
        else:
            self.outside_window += 1

    credit = self.credit
    if self.base < self.total:
        self.credit_min = min(self.credit_min, credit)
    self.credit_increases += credit > self.last_credit
    self.last_credit = credit
    # 递增版本号，并带上处理后的确认边界和窗口。
    self.generation += 1
    return ACK_FIELDS.pack(confirmed, self.base, credit, self.generation)
```

`self.base` 指向接下来要写入的分片。`accept()` 先核对序号和分片长度。已写入的分片（`seq < self.base`）和已缓存的分片（`seq in self.buffer`）只补发确认。首次到达且在接收范围内的分片先存入字典，随后从 `self.base` 开始连续写出。若分片不符合接收条件，`confirmed` 保持为 `NO_SEQ`，ACK 仍携带当前的累计确认边界和窗口。每次生成 ACK 时，版本号 `generation` 加 1，发送端据此判断窗口通告的新旧。

`credit` 取 `capacity - len(buffer)` 和 `total - base` 两者中较小的值。以表 1 的首包丢失测试为例，接收缓冲容量为 8，先到的 `SEQ 1–7` 占了 7 个位置，`base` 仍为 0，通告窗口随之缩到 1。重传的 `SEQ 0` 到达后，`while` 循环把 `SEQ 0–7` 一次按序写出，`base` 变成 8，缓存清空，接收窗口恢复到 8。该试次只重传了 1 次，且记录了发送端等待接收窗口的情况。 [协议源码](./rdt.py) · [正确性测试记录](./results/correctness.csv)

### 2.4 模拟限速、延迟与丢包

r1 给正反两个方向各建一个 `Direction` 实例。每个实例有 128 包发送队列、10 Mbps 速率和独立的伪随机数流。图 3 给出了一个报文从收到到转发的过程。

![r1 模拟入队、限速、队列满丢包、随机丢包和延迟转发](./results/udp-weak-network-relay-flowchart.png)

*图 3　报文成功入队并通过丢包判断后，按计算出的到达时间转发。*

`Direction.enqueue()` 处理排队、限速和随机丢包的逻辑见代码 8。`now`、`finishes` 和 `arrival` 均用纳秒表示。

**代码 8　模拟排队、限速、丢包和传播延迟**

```python
# 清理发送完毕的报文，队列仍满时丢弃新报文。
while self.queue and self.queue[0] <= now:
    self.queue.popleft()
if len(self.queue) >= self.capacity:
    stats['queue_drops'] += 1
    return ()

# 计入协议首部，按链路速率计算发送完成时刻。
wire_bytes = len(datagram) + IPV4_UDP_BYTES
serial_ns = (wire_bytes * 8 * NS_PER_SECOND + self.bitrate - 1) // self.bitrate
finishes = (self.queue[-1] if self.queue else now) + serial_ns
self.queue.append(finishes)
stats['wire_bytes'] += wire_bytes
stats['peak_queue'] = max(stats['peak_queue'], len(self.queue))

# 入队后分别判断指定丢包和随机丢包。
if action == 'drop':
    stats['fault_drops'] += 1
    return ()
if self.random.random() < self.loss:
    stats['random_drops'] += 1
    return ()

# 加上单向传播延迟，得到计划转发时刻。
arrival = finishes + self.delay_ns
```

队列里记的是各报文在模拟链路上的发送完成时刻。每次来包先移除已发送完毕的项。队列达到 128 包时，新报文直接丢弃并计入 `queue_drops`。能入队的报文以 UDP 载荷长度（包括自定义协议首部）再加 28 字节 IPv4/UDP 首部，换算成比特后除以链路速率，得到发送耗时。报文要等之前排队的包发完，自己的完成时刻就是 `finishes`。

丢包抽样在报文占用链路时隙之后，随机掉的包也消耗发送时间。队列满的包在入队前就被拒绝。未丢失的报文再等 `delay_ns`，从模拟发送完成时刻起便释放队列位置。单向延迟设为 20 ms 时，DATA 和 ACK 两程的传播时间约为 40 ms，实际确认还要算上排队和发送时间。

`relay()` 把待转发报文放进按到达时刻排序的最小堆 `scheduled`。主循环每轮先处理到期项（见代码 9），再用 `selectors.DefaultSelector` 等待两个非阻塞 UDP 套接字的收包事件。

**代码 9　按时转发并记录调度滞后**

```python
now = time.monotonic_ns()
# 按计划到达时刻转发已经到期的报文。
while scheduled and scheduled[0][0] <= now:
    due, _, output, destination, datagram = heapq.heappop(scheduled)
    try:
        output.sendto(datagram, destination)
    except OSError:
        socket_errors += 1
    # 记录本次转发调度的滞后时间。
    lag = now - due
    max_send_lag_ns = max(max_send_lag_ns, lag)
    lag_count += 1
    lag_sum_ns += lag
    now = time.monotonic_ns()
```

`heapq.heappop()` 每次取出到期最早的报文，`sendto()` 将它发往指定端点。每次套接字就绪后，最多连续读取 32 个包，避免突发流量让到期报文一直等候。代码用 `now - due` 记录处理时刻比计划转发时刻晚了多少，再汇总为 `mean_send_lag_ms` 和 `max_send_lag_ms`。这两项可与第 4.2 节讨论的调度波动对照。 [转发器源码](./relay.py)

### 2.5 自动测试与吞吐量统计

`bench.py` 的 `make_input()` 用固定的 SHAKE-256 输入生成指定长度的二进制文件。测试用的 10 MiB 和 2 MiB 文件都由它生成。`run_trial()` 先启动接收端，再启动转发器。两者都通过端口 `0` 请求系统分配端口，随后用 `ready` 事件报告实际端口。`start_service()` 等待进程就绪的过程见代码 10。

**代码 10　等待子进程就绪并读取端口**

```python
def start_service(script, *args):
    # 启动子进程，将输出接到管道。
    proc = subprocess.Popen(command(script, *args), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ)
            # 最多等待五秒。
            if not selector.select(5):
                raise BenchError(f'{script} did not become ready')
        line = proc.stdout.readline()
        ready = json.loads(line) if line else {}
        # 确认收到就绪事件，再返回实际监听端口。
        if ready.get('event') != 'ready':
            raise BenchError(f'{script} sent no ready event')
        return proc, ready['port']
    except (BenchError, ValueError) as error:
        _, stderr = stop_service(proc)
        raise BenchError(stderr.strip() or str(error)) from None
```

`Popen()` 把子进程的标准输出接到管道。`selector.select(5)` 最多等 5 秒，读到的第一行必须是 `ready` JSON 事件。`run_trial()` 用接收端返回的端口配置转发器，再把转发器返回的端口交给发送端。正确性测试还能传入 `drop:DATA:0` 等规则，转发器首次匹配后就移除该规则，后续报文走正常的转发流程。

`send_data()` 在发出首个 DATA 前用 `time.monotonic()` 记下时间，累计确认覆盖最后一个分片时结束数据阶段。这个区间包括等 ACK 和重传的时间。`run_trial()` 再检查收发进程的完成事件、文件长度以及两份文件的 MD5。只有成功的非空转发试次才计算吞吐量（见代码 11）。

**代码 11　计算有效吞吐量和带宽差距**

```python
# 通过检查后记录试次成功。
if not row['error']:
    row['status'] = 'ok'
    if size and not direct:
        # 按数据阶段耗时计算有效吞吐量，单位为兆比特每秒。
        goodput = size * 8 / row['data_seconds'] / 10 ** 6
        row.update(goodput_mbps=goodput, gap_mbps=RATE_MBPS - goodput)
```

`size` 以字节计，因此乘 8 换成比特，除以数据阶段秒数及 `10 ** 6` 得到 Mbps。与可用带宽的差距用 10 Mbps 减去这个值。计算时，分子只用原文件大小，协议首部和重发的字节都不计入。分母是数据阶段耗时，`START` 和 `FIN` 的握手时间计在这个区间之外。

性能矩阵由延迟、丢包率、发送窗口和随机种子四层枚举产生。每完成一轮就写一行 CSV。`summarize()` 按延迟、丢包率和窗口分组，给通过校验的试次计算均值和样本标准差。推荐窗口的筛选过程见代码 12，其中 `curve` 已经按窗口从小到大排列。

**代码 12　按 95% 阈值选取推荐窗口**

```python
# 只在三次试验均成功的窗口中筛选。
eligible = [item for item in curve if item['failed_runs'] == 0]
if eligible:
    best = max(item['mean_goodput_mbps'] for item in eligible)
    # 按窗口从小到大，取首个达到本组最高均值百分之九十五的窗口。
    next(item for item in eligible if item['mean_goodput_mbps'] >= 0.95 * best)[
        'recommended'] = True
```

每组先找三次都跑通的窗口，再从小到大取第一个达到本组最高平均吞吐量 95% 的窗口。`plot()` 将每种延迟画成一个子图，并用空心圆标出选中的窗口，见图 5。 [测试与绘图源码](./bench.py)

## 3. 实验过程与结果

先用短文件验证协议行为，再在课件给出的链路条件下传一次大文件。最后固定文件大小，批量改变延迟、丢包率和发送窗口（见图 4）。

![从协议正确性测试、10 MiB 文件传输和校验，到 216 次性能测试及绘图](./results/udp-experiment-workflow.png)

*图 4　先检查协议能否处理故障，再测大文件传输和不同窗口下的吞吐量。*

### 3.1 短文件与故障注入

`selftest` 先用发送窗口为 1 的短文件验证停等传输，再测空文件。其余试次让 r1 丢弃、延迟或复制指定报文，并检查重传、乱序和流控计数。六个试次的收发文件 MD5 均一致，观测结果见表 1。另有一项队列模型检查，用容量为 2 的队列验证发送时间、传播延迟和队列满丢包。

**表 1　协议正确性测试结果**

| 测试场景 | 观察结果 |
| --- | --- |
| 停等传输和末尾短分片 | 2401 字节完整送达，数据重传 0 次 |
| 空文件 | h1 生成 0 字节文件 |
| 首个 `DATA 0` 丢失 | 缓存 `SEQ 1–7` 后通告窗口减到 1，首包重传后窗口恢复 |
| 最后一个数据 ACK 丢失 | h2 重传 1 次，h1 识别重复分片并再次确认 |
| `START_ACK` 和 `FIN_ACK` 各丢一次 | `START` 和 `FIN` 分别重发 1 次 |
| 延迟 `DATA 0` 并复制 `DATA 1` | h1 记录 3 个乱序分片和 1 个重复分片，数据重传 0 次 |

[正确性测试记录](./results/correctness.csv)

### 3.2 在 20 ms、5% 丢包的链路上传文件

按 h1、r1、h2 的顺序启动三个进程。链路速率为 10 Mbps，单向延迟为 20 ms，每个方向的随机丢包率为 5%。发送窗口设为 256 包，接收缓冲设为 512 包。h2 发送脚本生成的 10 MiB 文件。

10,485,760 字节的数据阶段用时 **17.43 秒**，有效吞吐量为 **4.81 Mbps**，比链路设定的 10 Mbps 低 **5.19 Mbps**。发送端记录了 3603 次数据分片重传。r1 正反两个方向分别随机丢了 488、487 个包，正向队列另丢了 2724 个包。

用 `md5sum` 校验保存的两份文件，两份摘要均为 `6f9872b75dd5e4878461e4bab5b2076e`。用 `cmp` 逐字节比较，结果也一致。 [实测记录](./results/demo/example.csv) · [MD5 清单](./results/demo/checksums.md5)

### 3.3 测量各档窗口的有效吞吐量

性能测试共用同一个 2 MiB 文件。链路保持 10 Mbps，转发队列上限为 128 包，接收缓冲为 512 包，重传超时为 300 ms，并行度为 6。512 包是对前七档窗口的补测，沿用相同的文件、参数和种子。变化的参数列在表 2。

**表 2　性能测试参数组合**

| 参数 | 取值 |
| --- | --- |
| 单向延迟 | 5、20、50 ms |
| 每方向随机丢包率 | 0.1%、1%、5% |
| 发送窗口 | 4、8、16、32、64、128、256、512 包 |
| 每组重复 | 3 次，随机种子为 7、23、97 |

共测了 72 组、216 次，全部通过 MD5 校验。图 5 的每张子图对应一个单向延迟，三条曲线分别对应三档丢包率。点是三次试验的均值，误差棒表示一个样本标准差。

![三种单向延迟和丢包率下，有效吞吐量随发送窗口变化的曲线](./results/goodput.png)

*图 5　不同窗口对应的平均有效吞吐量，空心圆标出按 95% 规则选取的窗口。*

[原始测量数据](./results/matrix.csv) · [分组统计](./results/summary.csv)

## 4. 结果分析

### 4.1 窗口增加后为什么会变慢

在单向延迟 5 ms、随机丢包率 0.1% 时，窗口从 4 包增加到 128 包，平均吞吐量从 2.91 升至 8.75 Mbps（见表 3）。窗口只有 4 包时，发送端很快发满窗口，要等 ACK 返回才能继续。窗口调大后，可以让更多数据同时在途。

**表 3　5 ms、0.1% 丢包下的窗口性能对比**

| 窗口 | 吞吐量 | 标准差 | 重传 | 队列丢包 |
| ---: | ---: | ---: | ---: | ---: |
| 4 | 2.91 | 0.33 | 2.00 | 0.00 |
| 128 | 8.75 | 0.90 | 2.33 | 0.00 |
| 256 | 7.90 | 0.16 | 531.33 | 528.33 |
| 512 | 6.47 | 0.55 | 1591.67 | 1589.67 |

*吞吐量、重传和队列丢包为三次测量的均值。吞吐量及其样本标准差以 Mbps 计，窗口和队列丢包以包计，数据重传以次计。*

![单向延迟 5 ms、丢包率 0.1% 下四档窗口的平均有效吞吐量与平均队列丢包](./results/udp-window-throughput-queue-loss.png)

*图 6　128 包时吞吐量最高，调到 256、512 包后，队列丢包增加，吞吐量下降。*

128 包窗口下没有观察到队列丢包，256 包和 512 包时平均分别丢了 528.33 和 1589.67 包。结合 r1 的实现可以解释这种变化。发送端能连续发出一批分片，转发器仍按 10 Mbps 逐包发送。到达过于集中时，128 包队列先被填满，后面的报文得等发送端超时再补发，于是数据阶段变长。九种网络条件下，512 包的平均吞吐量都低于 256 包，差距随链路条件而变。 [队列丢包和重传统计](./results/summary.csv)

### 4.2 延迟、丢包率与窗口选择

固定窗口为 128 包、随机丢包率为 0.1% 时，单向延迟由 5 ms 增至 20、50 ms，平均吞吐量由 8.75 降至 8.25、7.44 Mbps。用 `10 Mbps × 2 × 单向延迟` 估算带宽时延积，再按每个 DATA 携带 1200 字节折算并向上取整，对应约 11、42、105 包。这给出了仅按传播时间估算的窗口量级。实测还受协议首部、排队、丢包和 300 ms 重传计时影响。

固定单向延迟为 20 ms、窗口为 256 包时，随机丢包率从 0.1% 提高到 1%、5%，平均吞吐量依次为 8.35、5.81、4.57 Mbps。DATA 丢失需要补发，最后一个数据 ACK 丢失也可能让已经送达的分片等到超时，表 1 中就测到了这种情况。

每种链路条件下，从三次都通过校验的窗口中，取平均吞吐量达到本组最高值 **95% 的最小窗口**。表 4 和图 7 给出了九组结果。例如在 20 ms、0.1% 丢包时，256 包测得 8.35 Mbps，128 包已达到 8.25 Mbps，因此选 128 包。

**表 4　各网络条件下的推荐窗口与吞吐量**

| 单向延迟 | 0.1% 丢包 | 1% 丢包 | 5% 丢包 |
| --- | --- | --- | --- |
| 5 ms | 128 包，8.75 Mbps | 256 包，6.67 Mbps | 256 包，4.41 Mbps |
| 20 ms | 128 包，8.25 Mbps | 256 包，5.81 Mbps | 256 包，4.57 Mbps |
| 50 ms | 256 包，7.95 Mbps | 256 包，5.51 Mbps | 256 包，4.17 Mbps |

![推荐窗口热力图，横轴为随机丢包率，纵轴为单向延迟，每格标出窗口与有效吞吐量](./results/udp-recommended-window-heatmap.png)

*图 7　九种链路条件下选出的发送窗口和对应的平均有效吞吐量。*

表 4 的推荐值对应本实验的 10 Mbps 链路、128 包队列和 300 ms 固定重传超时。固定随机种子可以复用转发器的抽样序列，并行进程共享本机 CPU，具体发包和转发时刻仍会随调度变化。原始 CSV 的 `mean_send_lag_ms` 和 `max_send_lag_ms` 记录了转发调度的滞后。

## 5. 网页演示

[UDP 链路实验室](./UDP链路实验室.html)可在本地浏览器离线打开。「动态演示」用 24 个分片演示协议行为。选择「首包丢失」时，`DATA 0` 被丢弃，提前到达的分片留在接收缓存里，直到 `DATA 0` 重传成功，接收端才连续交付（见图 8）。演示默认用 0.5× 播放，也可用 0.25×、暂停或单步。页面在首包丢失、乱序缓存、超时和窗口恢复时短暂停留，便于对照事件日志。

![网页演示首包丢失后，发送端超时重传 DATA 0](./results/report-screenshots/first-packet-retransmission.jpg)

*图 8　`DATA 0` 超时后重传，接收端补齐缺口并交付已经缓存的分片。*

「性能实测」区使用 216 次试验的汇总数据。切换延迟、丢包率和窗口后，可以查看平均吞吐量、标准差、重传和队列丢包（见图 9）。页面还能下载原始 CSV，并查看 10 MiB 文件传输的参数和校验结果。

![网页中的实测吞吐量曲线，单向延迟为 5 ms](./results/report-screenshots/measured-goodput-curve.jpg)

*图 9　网页对比了 5 ms 单向延迟下三种丢包率、八档发送窗口的实测吞吐量。*

## 6. 结论

六个正确性试次、10 MiB 弱网传输和 216 次性能测量均通过文件校验。首包丢失的试次串起了协议的几个关键动作。接收端先缓存乱序分片并收缩窗口，发送端到时只补发缺失分片，接收端再按序写入并恢复窗口（见图 10）。

发送窗口过大时，吞吐量会下降。最明显的一组是 5 ms、0.1% 丢包，窗口由 128 增至 512 包，平均吞吐量从 8.75 降到 6.47 Mbps，同时出现大量队列丢包和重传。本次实验按 95% 规则在九种条件中选出了两组 128 包、七组 256 包。

![实验总结图，归纳可靠性验证、推荐窗口选择依据和大窗口下吞吐量下降的原因](./results/udp-experiment-conclusion.png)

*图 10　文件校验验证传输结果，吞吐量、队列丢包和重传计数共同解释窗口选择。*

## 附录 复现命令

在项目根目录运行以下命令。Python 虚拟环境和 Matplotlib 的安装步骤见[运行说明](./README.md)。

```sh
run_dir=$(mktemp -d results/report-repro.XXXXXX)
.venv/bin/python bench.py selftest --output "$run_dir/correctness.csv"
.venv/bin/python bench.py example --window 256 --keep-files "$run_dir/demo" \
  --output "$run_dir/demo/example.csv"
(cd "$run_dir/demo" && md5sum -c checksums.md5 && cmp input-10485760.bin received.bin)
caffeinate -i .venv/bin/python bench.py matrix --jobs 6 --output "$run_dir/matrix.csv"
.venv/bin/python bench.py plot --csv "$run_dir/matrix.csv" \
  --summary "$run_dir/summary.csv" --output "$run_dir/goodput.png"
```

macOS 上也可运行 `md5 -q` 分别读取收发文件的摘要，再用 `cmp` 核对文件内容。

**AI 使用说明**　实验开发、数据核对使用了 AI 辅助。

**开发记录**　记录包括实验规划、协议实现、弱网模拟和测试验证。 [查看 AI 辅助开发记录（Markdown）](./session.md)
