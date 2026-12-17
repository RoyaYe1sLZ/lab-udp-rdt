#!/usr/bin/env python3
"""Emulate a bidirectional, bandwidth-limited IPv4 link on localhost."""

import argparse
from collections import deque
import heapq
import itertools
import math
import random
import selectors
import signal
import sys
import time

from rdt import Kind, HEADER, NUMBER, bounded_int, decode, event, udp_socket


LOCALHOST = '127.0.0.1'
IPV4_UDP_BYTES = 28
NS_PER_SECOND = 10 ** 9


def nonnegative(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError('expected a finite nonnegative number')
    return number


def fault_rule(value):
    parts = value.split(':')
    if len(parts) not in (2, 3) or parts[0] not in ('drop', 'duplicate', 'delay'):
        raise argparse.ArgumentTypeError('expected drop|duplicate|delay:KIND[:SEQ]')
    try:
        kind = Kind[parts[1]]
        seq = int(parts[2]) if len(parts) == 3 else None
    except (ValueError, KeyError):
        raise argparse.ArgumentTypeError('invalid packet kind or SEQ') from None
    if seq is not None and (kind not in (Kind.DATA, Kind.ACK) or not 0 <= seq < 2 ** 32):
        raise argparse.ArgumentTypeError('SEQ is only supported on DATA or ACK')
    return parts[0], kind, seq


class Faults:
    """Consume each rule on its first matching packet, for correctness tests."""

    def __init__(self, rules):
        self.rules = list(rules)

    def match(self, datagram):
        if not self.rules:
            return None
        packet = decode(datagram)
        if packet is None:
            return None
        kind = packet[0]
        seq = NUMBER.unpack_from(datagram, HEADER.size)[0] if kind in (Kind.DATA, Kind.ACK) else None
        for index, (_, match_kind, match_seq) in enumerate(self.rules):
            if kind == match_kind and match_seq in (None, seq):
                action, _, _ = self.rules.pop(index)
                return action
        return None


class Direction:
    def __init__(self, args, seed):
        self.bitrate = round(args.rate_mbps * 10 ** 6)
        self.delay_ns = round(args.delay_ms * 10 ** 6)
        self.loss = args.loss_pct / 100
        self.capacity = args.queue
        self.random = random.Random(seed)
        # The transmit queue holds packets until serialization finishes.
        # Packets propagating through the link are tracked separately.
        self.queue = deque()
        self.stats = dict(offered=0, wire_bytes=0, peak_queue=0, random_drops=0,
                          queue_drops=0, fault_drops=0, fault_duplicates=0, fault_delays=0)

    def enqueue(self, now, datagram, action):
        stats = self.stats
        stats['offered'] += 1
        while self.queue and self.queue[0] <= now:
            self.queue.popleft()
        if len(self.queue) >= self.capacity:
            stats['queue_drops'] += 1
            return ()

        wire_bytes = len(datagram) + IPV4_UDP_BYTES
        serial_ns = (wire_bytes * 8 * NS_PER_SECOND + self.bitrate - 1) // self.bitrate
        finishes = (self.queue[-1] if self.queue else now) + serial_ns
        self.queue.append(finishes)
        stats['wire_bytes'] += wire_bytes
        stats['peak_queue'] = max(stats['peak_queue'], len(self.queue))

        if action == 'drop':
            stats['fault_drops'] += 1
            return ()
        if self.random.random() < self.loss:
            stats['random_drops'] += 1
            return ()

        arrival = finishes + self.delay_ns
        if action == 'duplicate':
            stats['fault_duplicates'] += 1
            return arrival, arrival + 1_000_000
        if action == 'delay':
            stats['fault_delays'] += 1
            arrival += 20_000_000
        return (arrival,)


def relay(args):
    running = True

    def stop(_signal, _frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    forward = Direction(args, args.seed)
    reverse = Direction(args, args.seed ^ 0x9E3779B97F4A7C15)
    faults = Faults(args.fault)
    scheduled = []
    order = itertools.count()
    client = None
    socket_errors = 0
    max_send_lag_ns = lag_count = lag_sum_ns = 0

    with udp_socket((LOCALHOST, args.port)) as front, udp_socket((LOCALHOST, 0)) as back:
        server = (LOCALHOST, args.server_port)
        with selectors.DefaultSelector() as selector:
            for sock in (front, back):
                sock.setblocking(False)
                selector.register(sock, selectors.EVENT_READ)
            event('ready', port=front.getsockname()[1])
            try:
                while running:
                    now = time.monotonic_ns()
                    while scheduled and scheduled[0][0] <= now:
                        due, _, output, destination, datagram = heapq.heappop(scheduled)
                        try:
                            output.sendto(datagram, destination)
                        except OSError:
                            socket_errors += 1
                        lag = now - due
                        max_send_lag_ns = max(max_send_lag_ns, lag)
                        lag_count += 1
                        lag_sum_ns += lag
                        now = time.monotonic_ns()

                    wait = min(0.1, (scheduled[0][0] - now) / NS_PER_SECOND) if scheduled else 0.1
                    for key, _ in selector.select(wait):
                        is_forward = key.fileobj is front
                        direction = forward if is_forward else reverse
                        output = back if is_forward else front
                        # Bound each batch so a burst cannot stall due deliveries.
                        for _ in range(32):
                            try:
                                datagram, source = key.fileobj.recvfrom(65535)
                            except BlockingIOError:
                                break
                            except OSError:
                                socket_errors += 1
                                break
                            if is_forward and client is None:
                                client = source
                            expected_source = client if is_forward else server
                            if client is None or source != expected_source:
                                continue
                            destination = server if is_forward else client
                            arrivals = direction.enqueue(time.monotonic_ns(), datagram,
                                                         faults.match(datagram))
                            for arrival in arrivals:
                                heapq.heappush(scheduled, (arrival, next(order), output,
                                                          destination, datagram))
            finally:
                event('relay_stats', forward=forward.stats, reverse=reverse.stats,
                      socket_errors=socket_errors, unmatched_faults=len(faults.rules),
                      max_send_lag_ms=max_send_lag_ns / 10 ** 6,
                      mean_send_lag_ms=lag_sum_ns / max(1, lag_count) / 10 ** 6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=bounded_int(0, 65535), required=True)
    parser.add_argument('--server-port', type=bounded_int(1, 65535), required=True)
    parser.add_argument('--rate-mbps', type=nonnegative, default=10)
    parser.add_argument('--delay-ms', type=nonnegative, required=True, help='one-way delay')
    parser.add_argument('--loss-pct', type=nonnegative, required=True, help='loss per direction')
    parser.add_argument('--queue', type=bounded_int(1, 65535), default=128)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--fault', type=fault_rule, action='append', default=[])
    args = parser.parse_args()
    if args.rate_mbps < 0.000001 or args.loss_pct > 100:
        parser.error('rate must be at least 1 bit/s and loss must be at most 100%')
    try:
        relay(args)
    except OSError as error:
        print(f'relay: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
