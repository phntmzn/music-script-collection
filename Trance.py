#!/usr/bin/env python3
# Trance MIDI Generator — Python Standard Library Only
#
# Generate one track:
#   python3 Trance.py
#
# Generate 100 tracks:
#   python3 Trance.py --count 100
#
# Change tempo, length, or output folder:
#   python3 Trance.py --bpm 140 --bars 64 --output ~/Desktop/my-trance
#
# MIDI instrument patches are approximations. Load supersaw, pad, bass,
# pluck, and drum sounds in your DAW for the intended trance sound.

import argparse
import random
import struct
import time
from pathlib import Path

TICKS_PER_BEAT = 480
OUTPUT_DIR = Path.home() / "output_trance"

# General MIDI program numbers are zero-based.
SUPERSAW = 81          # Lead 2 (saw)
STRING_PAD = 48        # String Ensemble 1
SYNTH_BASS = 38        # Synth Bass 1
BRIGHT_PLUCK = 10      # Music Box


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


def add_controller(events, channel, controller, value, tick):
    events.append((tick, 0, bytes([0xB0 | channel, controller, value])))


def generate_trance(bpm, bars, seed):
    rng = random.Random(seed)
    events = []

    microseconds = round(60_000_000 / bpm)
    events.append((0, 0, b"\xFF\x51\x03" + microseconds.to_bytes(3, "big")))
    events.append((0, 0, b"\xFF\x58\x04\x04\x02\x18\x08"))

    # Lead, strings, bass, and pluck use separate MIDI channels.
    add_program(events, 0, SUPERSAW)
    add_program(events, 1, STRING_PAD)
    add_program(events, 2, SYNTH_BASS)
    add_program(events, 3, BRIGHT_PLUCK)

    beat = TICKS_PER_BEAT
    bar = beat * 4
    sixteenth = beat // 4

    tonic = rng.choice((48, 50, 52, 53, 55, 57, 59))
    minor = rng.random() < 0.35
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
    arrangements = (
        (0, 1, 2, 3),  # intro, build, breakdown, drop
        (0, 1, 2, 3),
        (0, 2, 1, 3),
    )
    section_order = []
    while len(section_order) < (bars + 3) // 4:
        section_order.extend(rng.choice(arrangements))

    lead_motifs = (
        (0, 2, 4, 2, 5, 4, 2, 1),
        (4, 2, 0, 2, 5, 4, 2, 4),
        (0, 4, 2, 5, 4, 2, 1, 2),
        (5, 4, 2, 0, 2, 4, 5, 4),
    )
    motif = rng.choice(lead_motifs)
    arp_order = (0, 1, 2, 1, 0, 1, 2, 1)

    for bar_index in range(bars):
        bar_start = bar_index * bar
        section = section_order[bar_index // 4]
        degree = progression[bar_index % 4]
        chord_root = tonic + scale[degree]
        chord = triads[degree]

        brightness = (40, 82, 52, 112)[section] + rng.randint(-5, 5)
        add_controller(events, 0, 74, brightness, bar_start)

        # Sustained strings open up in the breakdown and return for the drop.
        if section in (1, 2, 3):
            for interval in chord:
                add_note(
                    events,
                    bar_start,
                    bar - 32,
                    chord_root + interval + 12,
                    (64, 82, 70, 92)[section],
                    channel=1,
                )

        # Repeating up/down arpeggio, busier in the build and drop.
        arp_stride = 2 if section in (0, 2) else 1
        for step in range(0, 16, arp_stride):
            slot = step // arp_stride
            interval = chord[arp_order[slot % len(arp_order)]]
            octave = 24 if slot % 4 < 2 else 36
            add_note(
                events,
                bar_start + step * sixteenth,
                sixteenth * arp_stride - 10,
                chord_root + interval + octave,
                rng.randint(66, 98) if section != 3 else rng.randint(78, 108),
                channel=3,
            )

        # Rolling bass follows the chord root and fifth.
        bass_steps = (0, 4, 8, 12) if section != 2 else (0, 8)
        if section == 3:
            bass_steps = (0, 2, 4, 6, 8, 10, 12, 14)
        for step in bass_steps:
            bass_pitch = chord_root - 12
            if step in (4, 12):
                bass_pitch += 7
            add_note(
                events,
                bar_start + step * sixteenth,
                sixteenth * 2,
                bass_pitch,
                rng.randint(90, 116),
                channel=2,
            )

        # Supersaw motif enters in the build and becomes the drop hook.
        if section == 1:
            lead_steps = (0, 4, 8, 12)
        elif section == 3:
            lead_steps = (0, 2, 4, 6, 8, 10, 12, 14)
        else:
            lead_steps = ()

        for note_index, step in enumerate(lead_steps):
            scale_degree = motif[(note_index + bar_index) % len(motif)]
            pitch = tonic + scale[scale_degree] + 24
            add_note(
                events,
                bar_start + step * sixteenth,
                sixteenth * 3,
                pitch,
                rng.randint(82, 112),
                channel=0,
            )

        # Four-on-the-floor kick; the breakdown strips it back.
        if section == 2:
            kick_steps = (0,) if bar_index % 4 == 0 else ()
        else:
            kick_steps = (0, 4, 8, 12)
        for step in kick_steps:
            add_note(
                events,
                bar_start + step * sixteenth,
                90,
                36,
                118 if section == 3 else 106,
                channel=9,
            )

        # Build snare roll and dance-floor clap/snare accents.
        if section == 1:
            snare_steps = range(0, 16, 2)
        elif section == 2:
            snare_steps = (8,) if bar_index % 4 == 3 else ()
        else:
            snare_steps = (4, 12)

        for step in snare_steps:
            velocity = 76 + (step // 2) * 3 if section == 1 else 104
            start = bar_start + step * sixteenth
            add_note(events, start, 64, 39, velocity, channel=9)
            if section in (1, 3):
                add_note(events, start, 64, 38, velocity - 8, channel=9)

        # Hats build from eighth notes to a bright sixteenth-note drop.
        if section == 3:
            hat_steps = range(16)
        elif section == 2:
            hat_steps = range(0, 16, 4)
        else:
            hat_steps = range(0, 16, 2)

        for step in hat_steps:
            add_note(
                events,
                bar_start + step * sixteenth,
                32,
                42,
                rng.randint(54, 88),
                channel=9,
            )

        if section in (1, 3):
            for step in (2, 6, 10, 14):
                add_note(
                    events,
                    bar_start + step * sixteenth,
                    100,
                    46,
                    88,
                    channel=9,
                )

        if section == 3 and bar_index % 4 == 0:
            add_note(events, bar_start, 180, 49, 112, channel=9)

    return midi_track(events)


def save_midi(path, bpm, bars, seed):
    track = generate_trance(bpm, bars, seed)
    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS_PER_BEAT)

    # Exclusive creation protects earlier output files from being replaced.
    with path.open("xb") as output:
        output.write(header + track)


def main():
    parser = argparse.ArgumentParser(
        description="Generate trance MIDI with Python's standard library."
    )
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--bpm", type=int, default=138)
    parser.add_argument("--bars", type=int, default=64)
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
            path = args.output / f"trance_{index:06d}.mid"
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
