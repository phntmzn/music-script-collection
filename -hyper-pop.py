#!/usr/bin/env python3
# Hyper-Pop MIDI Generator — Python Standard Library Only
#
# Generate one track:
#   python3 hyper-pop.py
#
# Generate 100 tracks:
#   python3 hyper-pop.py --count 100
#
# Change tempo, length, or output folder:
#   python3 hyper-pop.py --bpm 165 --bars 32 --output ~/Desktop/my-hyperpop
#
# MIDI instrument patches are approximations; load synth, pad, bass, and
# drum sounds in your DAW for the intended hyper-pop sound.

import argparse
import random
import struct
import time
from pathlib import Path

TICKS_PER_BEAT = 480
OUTPUT_DIR = Path.home() / "output_hyperpop"

# General MIDI program numbers are zero-based.
SYNTH_LEAD = 81       # Lead 2 (saw)
WARM_PAD = 88         # Pad 1 (new age)
SYNTH_BASS = 38       # Synth Bass 1
MUSIC_BOX = 9         # Music Box


def vlq(value):
    """Encode an integer as a MIDI variable-length quantity."""
    value = max(0, int(value))
    buffer = value & 0x7F

    while value >> 7:
        value >>= 7
        buffer = (buffer << 8) | ((value & 0x7F) | 0x80)

    result = bytearray()

    while True:
        result.append(buffer & 0xFF)

        if buffer & 0x80:
            buffer >>= 8
        else:
            break

    return bytes(result)


def midi_track(events):
    """Build a MIDI track from absolute-tick events."""
    events.sort(key=lambda item: (item[0], item[1]))

    data = bytearray()
    previous_tick = 0

    for tick, _, event in events:
        data.extend(vlq(tick - previous_tick))
        data.extend(event)
        previous_tick = tick

    data.extend(b"\x00\xFF\x2F\x00")
    return b"MTrk" + struct.pack(">I", len(data)) + data


def add_note(events, start, duration, pitch, velocity, channel=0):
    """Add a MIDI note-on and note-off."""
    pitch = max(0, min(127, int(pitch)))
    velocity = max(1, min(127, int(velocity)))

    events.append((start, 1, bytes([0x90 | channel, pitch, velocity])))
    events.append((
        start + max(1, duration),
        0,
        bytes([0x80 | channel, pitch, 0]),
    ))


def add_program(events, channel, program):
    events.append((0, 0, bytes([0xC0 | channel, program])))


def generate_hyperpop(bpm, bars, seed):
    rng = random.Random(seed)
    events = []

    microseconds = round(60_000_000 / bpm)
    events.append((0, 0, b"\xFF\x51\x03" + microseconds.to_bytes(3, "big")))
    events.append((0, 0, b"\xFF\x58\x04\x04\x02\x18\x08"))

    # Lead, pad, bass, and bell-like pluck use separate MIDI channels.
    add_program(events, 0, SYNTH_LEAD)
    add_program(events, 1, WARM_PAD)
    add_program(events, 2, SYNTH_BASS)
    add_program(events, 3, MUSIC_BOX)

    beat = TICKS_PER_BEAT
    bar = beat * 4
    sixteenth = beat // 4

    tonic = rng.choice((48, 50, 52, 53, 55, 57, 59))
    minor = rng.choice((False, True))

    if minor:
        scale = (0, 2, 3, 5, 7, 8, 10)
        triads = (
            (0, 3, 7), (0, 3, 6), (0, 4, 7), (0, 3, 7),
            (0, 3, 7), (0, 4, 7), (0, 4, 7),
        )
        progressions = ((0, 6, 3, 4), (0, 5, 6, 3), (5, 3, 0, 6))
    else:
        scale = (0, 2, 4, 5, 7, 9, 11)
        triads = (
            (0, 4, 7), (0, 3, 7), (0, 3, 7), (0, 4, 7),
            (0, 4, 7), (0, 3, 7), (0, 3, 6),
        )
        progressions = ((0, 4, 5, 3), (5, 3, 0, 4), (0, 5, 3, 4))

    progression = rng.choice(progressions)

    # Verse, build, chorus/drop, and bridge arrangements.
    arrangements = (
        (0, 1, 2, 2),
        (0, 1, 2, 3),
        (0, 2, 1, 2),
    )
    section_order = []
    while len(section_order) < (bars + 3) // 4:
        section_order.extend(rng.choice(arrangements))

    lead_patterns = (
        (0, 2, 4, 6, 8, 10, 12, 14),
        tuple(range(16)),
        (0, 1, 3, 4, 6, 7, 8, 10, 11, 12, 14, 15),
        (0, 4, 8, 12),
    )
    kick_patterns = (
        (0, 8),
        (0, 4, 8, 12),
        (0, 4, 8, 12),
        (0, 8),
    )

    for bar_index in range(bars):
        bar_start = bar_index * bar
        section = section_order[bar_index // 4]
        degree = progression[bar_index % 4]
        chord_root = tonic + scale[degree]
        chord = triads[degree]

        # Sustained, bright chord bed.
        for interval in chord:
            add_note(
                events,
                bar_start,
                bar - 40,
                chord_root + interval + 12,
                rng.randint(68, 92),
                channel=1,
            )

        # Pop bass: steady in the drop, more spacious in verse and bridge.
        if section == 1:
            bass_steps = (0, 4, 8, 10, 12, 14)
        else:
            bass_steps = kick_patterns[section]

        for step in bass_steps:
            bass_pitch = chord_root - 12
            if section == 2 and step in (4, 12):
                bass_pitch += 7
            add_note(
                events,
                bar_start + step * sixteenth,
                sixteenth * 2,
                bass_pitch,
                rng.randint(92, 116),
                channel=2,
            )

        # A melodic hook: chord tones on strong beats, scale tones between.
        for step in lead_patterns[section]:
            if step % 4 == 0:
                interval = rng.choice(chord)
            else:
                interval = rng.choice(scale)
            octave = rng.choice((24, 36))
            pitch = tonic + interval + octave
            duration = sixteenth * (2 if section in (0, 3) else 1) - 12
            add_note(
                events,
                bar_start + step * sixteenth,
                duration,
                pitch,
                rng.randint(78, 112),
                channel=0,
            )

        # Sparkling pluck accents, especially in the chorus/drop.
        pluck_steps = (0, 6, 8, 14) if section == 2 else (0, 8) if section == 0 else ()
        for step in pluck_steps:
            pitch = chord_root + rng.choice(chord) + 24
            add_note(
                events,
                bar_start + step * sixteenth,
                sixteenth * 2,
                pitch,
                rng.randint(76, 108),
                channel=3,
            )

        # Four-on-the-floor kick and claps/snare give the drop a pop groove.
        for step in kick_patterns[section]:
            add_note(
                events,
                bar_start + step * sixteenth,
                70,
                36,
                112 if section == 2 else 98,
                channel=9,
            )

        snare_steps = (8,) if section == 3 else (4, 12)
        for step in snare_steps:
            start = bar_start + step * sixteenth
            add_note(events, start, 60, 38, 110, channel=9)
            add_note(events, start, 60, 39, 104, channel=9)

        hat_steps = range(16) if section == 1 else range(0, 16, 2)
        for step in hat_steps:
            start = bar_start + step * sixteenth
            add_note(
                events,
                start,
                36,
                42,
                rng.randint(58, 92),
                channel=9,
            )

        if section == 2:
            add_note(events, bar_start, 120, 49, 112, channel=9)
            for step in (6, 14):
                add_note(
                    events,
                    bar_start + step * sixteenth,
                    80,
                    46,
                    92,
                    channel=9,
                )

    return midi_track(events)


def save_midi(path, bpm, bars, seed):
    track = generate_hyperpop(bpm, bars, seed)
    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS_PER_BEAT)

    # Exclusive creation protects earlier output files from being replaced.
    with path.open("xb") as output:
        output.write(header + track)


def main():
    parser = argparse.ArgumentParser(
        description="Generate hyper-pop MIDI with Python's standard library."
    )
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--bpm", type=int, default=160)
    parser.add_argument("--bars", type=int, default=32)
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    if args.count < 0:
        parser.error("--count must be >= 0.")
    if not 20 <= args.bpm <= 300:
        parser.error("--bpm must be between 20 and 300.")
    if not 1 <= args.bars <= 1024:
        parser.error("--bars must be between 1 and 1024.")

    args.output.mkdir(parents=True, exist_ok=True)
    index = 1
    generated = 0

    try:
        while args.count == 0 or generated < args.count:
            path = args.output / f"hyperpop_{index:06d}.mid"
            if path.exists():
                index += 1
                continue

            try:
                save_midi(path, args.bpm, args.bars, time.time_ns() + index)
            except FileExistsError:
                index += 1
                continue

            print(f"Generated: {path}")
            index += 1
            generated += 1
    except KeyboardInterrupt:
        print(f"\nStopped after {generated} MIDI files.")


if __name__ == "__main__":
    main()
