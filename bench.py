#!/usr/bin/env python3
"""Run the UDP lab checks, collect measurements, and plot goodput."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
import csv
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import random
import selectors
import shutil
import statistics
import subprocess
import sys
import tempfile

from rdt import PAYLOAD_SIZE, RTO, bounded_int
from relay import Direction, IPV4_UDP_BYTES


ROOT = Path(__file__).resolve().parent
DELAYS = (5, 20, 50)
LOSSES = (0.1, 1.0, 5.0)
WINDOWS = (4, 8, 16, 32, 64, 128, 256, 512)
SEEDS = (7, 23, 97)
MIB = 1024 ** 2
RATE_MBPS = 10
QUEUE_PACKETS = 128
FIELDNAMES = (
    'case', 'delay_ms', 'loss_pct', 'send_window', 'receive_window', 'seed', 'jobs',
    'rate_mbps', 'queue_packets', 'payload_bytes', 'rto_ms', 'file_bytes', 'source_md5',
    'received_md5', 'status', 'error', 'data_seconds', 'goodput_mbps', 'gap_mbps',
    'data_retransmissions', 'start_retransmissions', 'fin_retransmissions', 'credit_stalls',
    'duplicates', 'out_of_order', 'outside_window', 'credit_min', 'credit_increases',
    'forward_random_drops', 'reverse_random_drops', 'forward_queue_drops',
    'reverse_queue_drops', 'forward_offered', 'reverse_offered', 'forward_wire_bytes',
    'reverse_wire_bytes', 'forward_peak_queue', 'reverse_peak_queue', 'fault_drops',
    'fault_delays', 'fault_duplicates', 'mean_send_lag_ms', 'max_send_lag_ms',
)


@dataclass(frozen=True)
class Scenario:
    case: str
    delay_ms: int
    loss_pct: float
    send_window: int
    receive_window: int = 512
    seed: int = 7


class BenchError(Exception):
    pass


def command(script, *args):
    return [sys.executable, str(ROOT / script), *map(str, args)]


def stop_service(proc):
    if proc.poll() is None:
        proc.terminate()
    try:
        return proc.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        return proc.communicate()


def start_service(script, *args):
    proc = subprocess.Popen(command(script, *args), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ)
            if not selector.select(5):
                raise BenchError(f'{script} did not become ready')
        line = proc.stdout.readline()
        ready = json.loads(line) if line else {}
        if ready.get('event') != 'ready':
            raise BenchError(f'{script} sent no ready event')
        return proc, ready['port']
    except (BenchError, ValueError) as error:
        _, stderr = stop_service(proc)
        raise BenchError(stderr.strip() or str(error)) from None


def find_event(stdout, kind):
    for line in stdout.splitlines():
        message = json.loads(line)
        if message.pop('event') == kind:
            return message
    return None


def md5(path):
    md5sum = shutil.which('md5sum')
    if md5sum:
        with path.open('rb') as source:
            result = subprocess.run([md5sum], stdin=source, text=True, capture_output=True)
    else:
        result = subprocess.run(['md5', '-q', str(path)], text=True, capture_output=True)
    if result.returncode:
        raise BenchError(result.stderr.strip() or 'md5 failed')
    return result.stdout.split(maxsplit=1)[0]


def make_input(directory, size):
    path = directory / f'input-{size}.bin'
    path.write_bytes(hashlib.shake_256(b'UDP reliable transfer lab v1').digest(size))
    return path, md5(path)


def relay_columns(stats):
    result = {name: stats[name] for name in ('mean_send_lag_ms', 'max_send_lag_ms')}
    for direction in ('forward', 'reverse'):
        for name in ('random_drops', 'queue_drops', 'offered', 'wire_bytes', 'peak_queue'):
            result[f'{direction}_{name}'] = stats[direction][name]
    for name in ('fault_drops', 'fault_delays', 'fault_duplicates'):
        result[name] = stats['forward'][name] + stats['reverse'][name]
    return result


def run_trial(scenario, source, source_md5, *, jobs=1, faults=(), direct=False, received_path=None):
    size = source.stat().st_size
    row = dict(asdict(scenario), jobs=jobs, file_bytes=size, source_md5=source_md5,
               rate_mbps=RATE_MBPS, queue_packets=QUEUE_PACKETS, payload_bytes=PAYLOAD_SIZE,
               rto_ms=round(RTO * 1000), status='failed', error='')
    receiver = emulator = None
    sent = received = relay_stats = None
    with tempfile.TemporaryDirectory(prefix='rdt-trial-') as path:
        output = received_path if received_path is not None else Path(path) / 'received.bin'
        try:
            receiver, port = start_service('rdt.py', 'recv', '--port', 0, '--output', output,
                                           '--window', scenario.receive_window)
            if not direct:
                fault_args = [arg for fault in faults for arg in ('--fault', fault)]
                emulator, port = start_service(
                    'relay.py', '--port', 0, '--server-port', port, '--rate-mbps', RATE_MBPS,
                    '--delay-ms', scenario.delay_ms, '--loss-pct', scenario.loss_pct,
                    '--queue', QUEUE_PACKETS, '--seed', scenario.seed, *fault_args,
                )
            sender = subprocess.run(
                command('rdt.py', 'send', '--port', port, '--file', source,
                        '--window', scenario.send_window),
                text=True, capture_output=True, timeout=240,
            )
            if sender.returncode:
                raise BenchError(sender.stderr.strip() or f'sender exited {sender.returncode}')
            sent = find_event(sender.stdout, 'sent')
            if sent is None:
                raise BenchError('sender emitted no completion event')
            if not output.is_file():
                raise BenchError('receiver produced no file')
            row['received_md5'] = md5(output)
            if row['received_md5'] != source_md5:
                raise BenchError('source and received MD5 differ')
        except (BenchError, OSError, ValueError, subprocess.TimeoutExpired) as error:
            row['error'] = str(error)
        finally:
            if emulator is not None:
                stdout, stderr = stop_service(emulator)
                relay_stats = find_event(stdout, 'relay_stats')
                if relay_stats is None and not row['error']:
                    row['error'] = stderr.strip() or 'relay emitted no statistics'
            if receiver is not None:
                stdout, stderr = stop_service(receiver)
                received = find_event(stdout, 'received')
                if received is None and not row['error']:
                    row['error'] = stderr.strip() or 'receiver emitted no completion event'

    if sent is not None:
        row.update(sent)
        if sent['file_bytes'] != size:
            row['error'] = row['error'] or 'sender file size mismatch'
            row['file_bytes'] = size
    if received is not None:
        if received.pop('file_bytes') != size:
            row['error'] = row['error'] or 'receiver file size mismatch'
        row.update(received)
    if relay_stats is not None:
        row.update(relay_columns(relay_stats))
        if relay_stats['socket_errors'] or relay_stats['unmatched_faults']:
            row['error'] = row['error'] or 'relay socket error or unmatched fault rule'
    if not row['error']:
        row['status'] = 'ok'
        if size and not direct:
            goodput = size * 8 / row['data_seconds'] / 10 ** 6
            row.update(goodput_mbps=goodput, gap_mbps=RATE_MBPS - goodput)
    return row


def require(condition, message):
    if not condition:
        raise BenchError(message)


def check_queue_model():
    args = argparse.Namespace(rate_mbps=10, delay_ms=20, loss_pct=0, queue=2)
    direction = Direction(args, 7)
    datagram = b'x' * 1200
    serial = (len(datagram) + IPV4_UDP_BYTES) * 800
    require(direction.enqueue(0, datagram, None) == (20_000_000 + serial,),
            'egress did not apply serialization and propagation delay')
    require(direction.enqueue(0, datagram, 'drop') == (), 'marked packet was delivered')
    require(direction.enqueue(0, datagram, None) == (), 'full queue did not drop a packet')
    require(direction.stats['queue_drops'] == 1, 'queue drop was not counted')
    require(direction.enqueue(serial, datagram, None) == (20_000_000 + 3 * serial,),
            'lost packet failed to consume airtime or propagation occupied the send queue')


def selftest(args):
    check_queue_model()
    rows = []
    # Each entry specifies required observations for the actual subprocesses.
    cases = (
        (Scenario('stop-and-wait', 0, 0, 1), PAYLOAD_SIZE * 2 + 1, True, (),
         {'data_retransmissions': 0}),
        (Scenario('empty', 0, 0, 4), 0, True, (), {'file_bytes': 0, 'data_seconds': 0}),
        (Scenario('drop-data-flow-control', 0, 0, 32, 8), PAYLOAD_SIZE * 24 + 17, False,
         ('drop:DATA:0',), {'fault_drops': 1, 'data_retransmissions': 1, 'out_of_order': 7,
                            'credit_min': 1, 'credit_increases': 1, 'outside_window': 0}),
        (Scenario('drop-last-ack', 0, 0, 4), PAYLOAD_SIZE * 2 + 1, False, ('drop:ACK:2',),
         {'fault_drops': 1, 'data_retransmissions': 1, 'duplicates': 1}),
        (Scenario('drop-start-and-fin-ack', 0, 0, 4), PAYLOAD_SIZE + 11, False,
         ('drop:START_ACK', 'drop:FIN_ACK'),
         {'fault_drops': 2, 'start_retransmissions': 1, 'fin_retransmissions': 1}),
        (Scenario('reorder-and-duplicate', 0, 0, 4), PAYLOAD_SIZE * 3 + 1, False,
         ('delay:DATA:0', 'duplicate:DATA:1'),
         {'fault_delays': 1, 'fault_duplicates': 1, 'out_of_order': 3,
          'duplicates': 1, 'data_retransmissions': 0}),
    )
    with tempfile.TemporaryDirectory(prefix='rdt-checks-') as temp:
        for scenario, size, direct, faults, expected in cases:
            source, digest = make_input(Path(temp), size)
            row = run_trial(scenario, source, digest, direct=direct, faults=faults)
            if row['status'] == 'ok':
                mismatches = [f'{key}={row.get(key)}, expected {value}' for key, value in
                              expected.items() if row.get(key) != value]
                if mismatches:
                    row.update(status='failed', error='; '.join(mismatches))
                if scenario.case == 'drop-data-flow-control' and not row['credit_stalls']:
                    row.update(status='failed', error='sender did not wait for receive credit')
            rows.append(row)
            print(f"{row['status']} {scenario.case} {row['error']}".rstrip(), flush=True)
    if args.output:
        write_rows(args.output, rows, FIELDNAMES)
    return int(any(row['status'] != 'ok' for row in rows))


def write_rows(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


def example(args):
    size = 10 * MIB
    with ExitStack() as stack:
        received_path = None
        if args.keep_files is None:
            directory = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='rdt-example-')))
        else:
            directory = args.keep_files
            received_path = directory / 'received.bin'
            checksum_path = directory / 'checksums.md5'
            require(args.output.resolve() not in {path.resolve() for path in
                    (directory / f'input-{size}.bin', received_path, checksum_path)},
                    'CSV output path conflicts with a demo file')
            directory.mkdir(parents=True)
        source, digest = make_input(directory, size)
        row = run_trial(Scenario('example-10mib', 20, 5, args.window), source, digest,
                        received_path=received_path)
        if received_path is not None and row['status'] == 'ok':
            checksum_path.write_text(f'{digest}  {source.name}\n'
                                     f'{row["received_md5"]}  {received_path.name}\n',
                                     encoding='ascii')
    write_rows(args.output, [row], FIELDNAMES)
    print(json.dumps(row, indent=2), flush=True)
    return int(row['status'] != 'ok')


def trial_key(row):
    return (int(row['delay_ms']), float(row['loss_pct']), int(row['send_window']), int(row['seed']))


def existing_trials(path, source_md5, jobs):
    if not path.exists() or not path.stat().st_size:
        return {}
    with path.open(encoding='utf-8', newline='') as file:
        rows = csv.DictReader(file)
        require(tuple(rows.fieldnames or ()) == FIELDNAMES, 'existing CSV has a different schema')
        found = {}
        for row in rows:
            key = trial_key(row)
            require(key not in found, f'existing CSV repeats trial {key}')
            require(row['case'] == 'matrix' and row['source_md5'] == source_md5
                    and int(row['jobs']) == jobs and int(row['receive_window']) == 512
                    and int(row['rate_mbps']) == RATE_MBPS and int(row['queue_packets']) == QUEUE_PACKETS
                    and int(row['payload_bytes']) == PAYLOAD_SIZE
                    and int(row['rto_ms']) == round(RTO * 1000),
                    'existing CSV uses different experiment parameters; choose another output path')
            found[key] = row
    return found


def matrix(args):
    scenarios = [Scenario('matrix', delay, loss, window, seed=seed) for delay in DELAYS
                 for loss in LOSSES for window in WINDOWS for seed in SEEDS]
    random.Random(20261207).shuffle(scenarios)
    keys = {trial_key(asdict(scenario)) for scenario in scenarios}
    with tempfile.TemporaryDirectory(prefix='rdt-matrix-') as temp:
        source, digest = make_input(Path(temp), 2 * MIB)
        completed = existing_trials(args.output, digest, args.jobs)
        require(completed.keys() <= keys, 'existing CSV contains trials outside the matrix')
        pending = [scenario for scenario in scenarios if trial_key(asdict(scenario)) not in completed]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        needs_header = not args.output.exists() or not args.output.stat().st_size
        print(f'{len(completed)} saved, {len(pending)} to run, {args.jobs} job(s)', flush=True)
        with args.output.open('a', encoding='utf-8', newline='') as file:
            writer = csv.DictWriter(file, FIELDNAMES)
            if needs_header:
                writer.writeheader()
                file.flush()
            with ThreadPoolExecutor(max_workers=args.jobs) as executor:
                futures = [executor.submit(run_trial, scenario, source, digest, jobs=args.jobs)
                           for scenario in pending]
                try:
                    for future in as_completed(futures):
                        row = future.result()
                        writer.writerow(row)
                        file.flush()
                        completed[trial_key(row)] = row
                        rate = row.get('goodput_mbps', 0)
                        print(f"[{len(completed):3}/{len(scenarios)}] delay={row['delay_ms']} ms "
                              f"loss={row['loss_pct']}% W={row['send_window']} seed={row['seed']} "
                              f"{row['status']} {rate:.3f} Mbps {row['error']}".rstrip(), flush=True)
                except KeyboardInterrupt:
                    for future in futures:
                        future.cancel()
                    raise
    return int(any(row['status'] != 'ok' for row in completed.values()))


def summarize(rows):
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        key = trial_key(row)
        require(key not in seen and row['case'] == 'matrix', f'invalid or repeated matrix trial {key}')
        seen.add(key)
        groups[key[:3]].append(row)

    windows = tuple(sorted({key[2] for key in seen}))
    require(windows in (WINDOWS, WINDOWS[:-1]), 'CSV contains an incomplete or unknown window sweep')
    summary = []
    for delay in DELAYS:
        for loss in LOSSES:
            curve = []
            for window in windows:
                trials = groups.pop((delay, loss, window), [])
                require({int(trial['seed']) for trial in trials} == set(SEEDS),
                        f'incomplete trials for delay={delay}, loss={loss}, W={window}')
                passed = [trial for trial in trials if trial['status'] == 'ok'
                          and trial['source_md5'] == trial['received_md5']]
                rates = [float(trial['goodput_mbps']) for trial in passed]
                queue_drops = [int(trial['forward_queue_drops']) + int(trial['reverse_queue_drops'])
                               for trial in passed]
                retx = [int(trial['data_retransmissions']) for trial in passed]
                curve.append(dict(delay_ms=delay, loss_pct=loss, send_window=window,
                                  successful_runs=len(passed), failed_runs=len(trials) - len(passed),
                                  mean_goodput_mbps=statistics.mean(rates) if rates else None,
                                  stdev_mbps=statistics.stdev(rates) if len(rates) > 1 else None,
                                  mean_retransmissions=statistics.mean(retx) if retx else None,
                                  mean_queue_drops=statistics.mean(queue_drops) if queue_drops else None,
                                  recommended=False))
            # Recommend only windows whose three repetitions all delivered the file.
            eligible = [item for item in curve if item['failed_runs'] == 0]
            if eligible:
                best = max(item['mean_goodput_mbps'] for item in eligible)
                next(item for item in eligible if item['mean_goodput_mbps'] >= 0.95 * best)[
                    'recommended'] = True
            summary.extend(curve)
    require(not groups, 'CSV contains trials outside the matrix')
    return summary


def plot(args):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    with args.csv.open(encoding='utf-8', newline='') as file:
        summary = summarize(csv.DictReader(file))
    windows = sorted({item['send_window'] for item in summary})
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 5.2), sharey=True)
    fig.subplots_adjust(left=0.064, right=0.987, top=0.79, bottom=0.15, wspace=0.06)
    for axis, delay in zip(axes, DELAYS):
        axis.set(xscale='log', xlim=(windows[0] / 1.15, windows[-1] * 1.15), ylim=(0, 10.5),
                 title=f'{delay} ms one-way delay')
        axis.set_xticks(windows, labels=windows)
        axis.minorticks_off()
        axis.grid(axis='y', alpha=0.25)
        axis.axhline(RATE_MBPS, color='gray', linestyle='--', linewidth=1, label='10 Mbps link')
        for loss, color, marker in zip(LOSSES, ('#1769aa', '#12765c', '#b53c2b'), ('o', 's', '^')):
            curve = [item for item in summary if (item['delay_ms'], item['loss_pct']) == (delay, loss)]
            means = [item['mean_goodput_mbps'] if item['mean_goodput_mbps'] is not None
                     else float('nan') for item in curve]
            errors = [item['stdev_mbps'] or 0 for item in curve]
            axis.errorbar(windows, means, yerr=errors, capsize=3, color=color, marker=marker,
                          markersize=4, label=f'{loss:g}% loss per direction')
            for item in curve:
                if item['recommended']:
                    axis.scatter(item['send_window'], item['mean_goodput_mbps'], s=121,
                                 facecolors='none', edgecolors=color, linewidths=1.5)
    axes[0].set_ylabel('Effective throughput (Mbps)')
    fig.legend(*axes[0].get_legend_handles_labels(), loc='upper center',
               bbox_to_anchor=(0.5, 0.92), ncols=4, frameon=False, fontsize=9)
    fig.suptitle('UDP reliable transfer on a simulated 10 Mbps link', weight='bold', y=0.97)
    fig.supxlabel('Send window (packets)  |  Mean ± sample SD, 3 runs per setting  |  Rings mark selected windows',
                  fontsize=10, y=0.035)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180, facecolor='white')
    plt.close(fig)
    write_rows(args.summary, summary, tuple(summary[0]))
    for item in summary:
        if item['recommended']:
            print(f"{item['delay_ms']:2} ms, {item['loss_pct']:g}%: W={item['send_window']:3} "
                  f"({item['mean_goodput_mbps']:.3f} Mbps)")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    check = commands.add_parser('selftest', help='run deterministic correctness checks')
    check.add_argument('--output', type=Path)
    check.set_defaults(handler=selftest)
    demo = commands.add_parser('example', help='transfer 10 MiB at 20 ms and 5%% loss')
    demo.add_argument('--window', type=bounded_int(1, 65535), default=64)
    demo.add_argument('--output', type=Path, default=Path('results/example.csv'))
    demo.add_argument('--keep-files', type=Path, metavar='NEW_DIR',
                      help='save the input, received file, and MD5 manifest in a new directory')
    demo.set_defaults(handler=example)
    sweep = commands.add_parser('matrix', help='run or resume the performance matrix')
    sweep.add_argument('--output', type=Path, default=Path('results/matrix.csv'))
    sweep.add_argument('--jobs', type=bounded_int(1, 16), default=1)
    sweep.set_defaults(handler=matrix)
    chart = commands.add_parser('plot', help='generate the goodput plot and summary CSV')
    chart.add_argument('--csv', type=Path, default=Path('results/matrix.csv'))
    chart.add_argument('--output', type=Path, default=Path('results/goodput.png'))
    chart.add_argument('--summary', type=Path, default=Path('results/summary.csv'))
    chart.set_defaults(handler=plot)
    args = parser.parse_args()
    try:
        return args.handler(args)
    except (BenchError, OSError, ValueError, ImportError) as error:
        print(f'bench: {error}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
