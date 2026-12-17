#!/usr/bin/env python3
"""Send one file reliably over IPv4 UDP."""

import argparse
from collections import OrderedDict
from dataclasses import dataclass
from enum import IntEnum
import json
import os
from pathlib import Path
import secrets
import socket
import struct
import sys
import tempfile
import time


PAYLOAD_SIZE = 1200
RTO = 0.300
MAX_ATTEMPTS = 30
RECEIVER_LINGER = RTO * MAX_ATTEMPTS + 1
MAX_WINDOW = 65535
NO_SEQ = (1 << 32) - 1
HEADER = struct.Struct('!4sBQ')
FILE_SIZE = struct.Struct('!Q')
NUMBER = struct.Struct('!I')
ACK_FIELDS = struct.Struct('!IIIQ')
MAGIC = b'RDT1'


class Kind(IntEnum):
    START = 1
    START_ACK = 2
    DATA = 3
    ACK = 4
    FIN = 5
    FIN_ACK = 6


BODY_SIZES = {
    Kind.START: FILE_SIZE.size,
    Kind.START_ACK: NUMBER.size,
    Kind.ACK: ACK_FIELDS.size,
    Kind.FIN: 0,
    Kind.FIN_ACK: 0,
}


class TransferError(Exception):
    pass


def encode(kind, session, body=b''):
    return HEADER.pack(MAGIC, kind, session) + body


def decode(datagram):
    if len(datagram) < HEADER.size:
        return None
    magic, raw_kind, session = HEADER.unpack_from(datagram)
    if magic != MAGIC:
        return None
    try:
        kind = Kind(raw_kind)
    except ValueError:
        return None
    body = datagram[HEADER.size:]
    if kind == Kind.DATA:
        if not NUMBER.size < len(body) <= NUMBER.size + PAYLOAD_SIZE:
            return None
    elif len(body) != BODY_SIZES[kind]:
        return None
    return kind, session, body


def segment_count(size):
    return (size + PAYLOAD_SIZE - 1) // PAYLOAD_SIZE


def segment_size(size, seq):
    return min(PAYLOAD_SIZE, size - seq * PAYLOAD_SIZE)


def udp_socket(address):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024 * 1024)
        sock.bind(address)
    except OSError:
        sock.close()
        raise
    return sock


def event(name, **fields):
    print(json.dumps({'event': name, **fields}), flush=True)


def exchange(sock, session, request, reply, body=b''):
    datagram = encode(request, session, body)
    for attempt in range(1, MAX_ATTEMPTS + 1):
        sock.send(datagram)
        deadline = time.monotonic() + RTO
        while (remaining := deadline - time.monotonic()) > 0:
            sock.settimeout(remaining)
            try:
                packet = decode(sock.recv(65535))
            except TimeoutError:
                break
            if packet and packet[:2] == (reply, session):
                return packet[2], attempt - 1
    raise TransferError(f'{reply.name} missing after {MAX_ATTEMPTS} attempts')


@dataclass
class InFlight:
    datagram: bytes
    deadline: float
    attempts: int = 1


def send_data(sock, source, size, session, send_window, credit):
    total = segment_count(size)
    base = next_seq = generation = retransmissions = credit_stalls = 0
    start = None
    # Deadlines are ordered by the most recent send time because the RTO is fixed.
    pending = OrderedDict()
    while base < total:
        while next_seq < min(total, base + send_window, base + credit):
            expected = segment_size(size, next_seq)
            payload = source.read(expected)
            if len(payload) != expected:
                raise TransferError('input file shrank during transfer')
            datagram = encode(Kind.DATA, session, NUMBER.pack(next_seq) + payload)
            sent_at = time.monotonic()
            if start is None:
                start = sent_at
            sock.send(datagram)
            pending[next_seq] = InFlight(datagram, sent_at + RTO)
            next_seq += 1
        if next_seq < min(total, base + send_window):
            credit_stalls += 1

        if not pending:
            raise TransferError('no packet in flight with data remaining')
        while True:
            seq, flight = next(iter(pending.items()))
            now = time.monotonic()
            if flight.deadline > now:
                break
            if flight.attempts == MAX_ATTEMPTS:
                raise TransferError(f'DATA {seq} unconfirmed after {MAX_ATTEMPTS} attempts')
            sock.send(flight.datagram)
            flight.deadline = now + RTO
            flight.attempts += 1
            pending.move_to_end(seq)
            retransmissions += 1

        sock.settimeout(max(flight.deadline - time.monotonic(), 0.000001))
        try:
            packet = decode(sock.recv(65535))
        except TimeoutError:
            continue
        if not packet or packet[:2] != (Kind.ACK, session):
            continue
        ack_seq, ack_base, advertised, ack_generation = ACK_FIELDS.unpack(packet[2])
        if ack_base > next_seq or advertised > min(MAX_WINDOW, total - ack_base):
            continue
        if ack_generation > generation and ack_base >= base:
            for seq in range(base, ack_base):
                pending.pop(seq, None)
            base, credit, generation = ack_base, advertised, ack_generation
        pending.pop(ack_seq, None)

    return {
        'data_seconds': time.monotonic() - start if start is not None else 0.0,
        'data_retransmissions': retransmissions,
        'credit_stalls': credit_stalls,
    }


def send_file(args):
    session = secrets.randbits(64)
    with args.file.open('rb') as source, udp_socket((args.bind, args.local_port)) as sock:
        size = os.fstat(source.fileno()).st_size
        total = segment_count(size)
        if total >= NO_SEQ:
            raise TransferError('input exceeds the sequence space')
        sock.connect((args.host, args.port))
        initial, start_retries = exchange(sock, session, Kind.START, Kind.START_ACK,
                                          FILE_SIZE.pack(size))
        credit, = NUMBER.unpack(initial)
        if credit > min(MAX_WINDOW, total) or (total and not credit):
            raise TransferError('invalid initial receive window')
        stats = send_data(sock, source, size, session, args.window, credit)
        if source.read(1):
            raise TransferError('input file grew during transfer')
        _, fin_retries = exchange(sock, session, Kind.FIN, Kind.FIN_ACK)
    event('sent', file_bytes=size, start_retransmissions=start_retries,
          fin_retransmissions=fin_retries, **stats)


class ReceiveWindow:
    def __init__(self, output, size, capacity):
        self.output = output
        self.size = size
        self.total = segment_count(size)
        self.capacity = capacity
        self.base = self.written = self.generation = 0
        self.buffer = {}
        self.duplicates = self.out_of_order = self.outside_window = 0
        self.last_credit = self.credit
        self.credit_min = self.credit
        self.credit_increases = 0

    @property
    def credit(self):
        return min(self.capacity - len(self.buffer), self.total - self.base)

    def accept(self, body):
        seq, = NUMBER.unpack_from(body)
        payload = body[NUMBER.size:]
        confirmed = NO_SEQ
        if seq < self.total and len(payload) == segment_size(self.size, seq):
            if seq < self.base or seq in self.buffer:
                self.duplicates += 1
                confirmed = seq
            elif seq < self.base + self.capacity:
                if seq != self.base:
                    self.out_of_order += 1
                self.buffer[seq] = payload
                confirmed = seq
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
        self.generation += 1
        return ACK_FIELDS.pack(confirmed, self.base, credit, self.generation)


def receive_file(args):
    if os.path.lexists(args.output):
        raise TransferError(f'output already exists: {args.output}')

    temp_path = None
    output = None
    sender = session = window = None
    completed = False
    try:
        with udp_socket((args.host, args.port)) as sock:
            event('ready', port=sock.getsockname()[1])
            deadline = time.monotonic() + args.idle_timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    if completed:
                        return
                    raise TransferError('receiver idle timeout')
                sock.settimeout(remaining)
                try:
                    datagram, address = sock.recvfrom(65535)
                except TimeoutError:
                    if completed:
                        return
                    raise TransferError('receiver idle timeout') from None
                packet = decode(datagram)
                if not packet:
                    continue
                kind, packet_session, body = packet
                if sender is None and kind == Kind.START:
                    size, = FILE_SIZE.unpack(body)
                    if segment_count(size) >= NO_SEQ:
                        continue
                    output = tempfile.NamedTemporaryFile(
                        dir=args.output.parent, prefix=f'.{args.output.name}.',
                        suffix='.part', delete=False,
                    )
                    temp_path = Path(output.name)
                    sender, session = address, packet_session
                    window = ReceiveWindow(output, size, args.window)
                    initial_ack = encode(Kind.START_ACK, session, NUMBER.pack(window.credit))
                    deadline = time.monotonic() + args.idle_timeout
                if (address, packet_session) != (sender, session):
                    continue
                if kind == Kind.START and not completed:
                    sock.sendto(initial_ack, sender)
                elif kind == Kind.DATA and not completed:
                    ack = window.accept(body)
                    sock.sendto(encode(Kind.ACK, session, ack), sender)
                    deadline = time.monotonic() + args.idle_timeout
                elif kind == Kind.FIN and window.base == window.total:
                    if not completed:
                        output.close()
                        if window.written != window.size:
                            raise TransferError('received size does not match START')
                        # Publish atomically without overwriting an existing destination.
                        os.link(temp_path, args.output)
                        temp_path.unlink()
                        completed = True
                        deadline = time.monotonic() + RECEIVER_LINGER
                        event('received', file_bytes=window.written,
                              duplicates=window.duplicates, out_of_order=window.out_of_order,
                              outside_window=window.outside_window, credit_min=window.credit_min,
                              credit_increases=window.credit_increases)
                    sock.sendto(encode(Kind.FIN_ACK, session), sender)
    finally:
        if output is not None:
            output.close()
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def bounded_int(low, high):
    def parse(value):
        number = int(value)
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f'expected {low}–{high}')
        return number

    return parse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest='command', required=True)
    send = subcommands.add_parser('send', help='send one file')
    send.add_argument('--host', default='127.0.0.1', help='destination IPv4 address')
    send.add_argument('--port', type=bounded_int(1, 65535), required=True)
    send.add_argument('--bind', default='127.0.0.1', help='local IPv4 address')
    send.add_argument('--local-port', type=bounded_int(0, 65535), default=0)
    send.add_argument('--file', type=Path, required=True)
    send.add_argument('--window', type=bounded_int(1, MAX_WINDOW), default=64)
    send.set_defaults(handler=send_file)

    recv = subcommands.add_parser('recv', help='receive one file')
    recv.add_argument('--host', default='127.0.0.1', help='local IPv4 address')
    recv.add_argument('--port', type=bounded_int(0, 65535), required=True)
    recv.add_argument('--output', type=Path, required=True)
    recv.add_argument('--window', type=bounded_int(1, MAX_WINDOW), default=512)
    recv.add_argument('--idle-timeout', type=bounded_int(1, 3600), default=30)
    recv.set_defaults(handler=receive_file)

    args = parser.parse_args()
    try:
        args.handler(args)
    except (OSError, TransferError) as error:
        print(f'rdt: {error}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == '__main__':
    sys.exit(main())
