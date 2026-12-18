#!/usr/bin/env python3
# Techno MIDI Generator — Python Standard Library Only
#
# Generate one track:
#   python3 Techno.py
#
# Generate 100 tracks:
#   python3 Techno.py --count 100
#
# Change tempo, length, or output folder:
#   python3 Techno.py --bpm 132 --bars 64 --output ~/Desktop/my-techno
#
# MIDI instrument patches are approximations. Load synth, bass, pad, and
# drum-machine sounds in your DAW for the intended techno sound.

import argparse
import random
import struct
import time
from pathlib import Path

TICKS_PER_BEAT = 480
OUTPUT_DIR = Path.home() / "output_techno"

# General MIDI program numbers are zero-based.
SYNTH_LEAD = 81       # Lead 2 (saw)
WARM_PAD = 88         # Pad 1 (new age)
SYNTH_BASS = 38       # Synth Bass 1
SYNTH_STAB = 62       # Synth Brass 1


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


def generate_techno(bpm, bars, seed):
    rng = random.Random(seed)
    events = []

    microseconds = round(60_000_000 / bpm)
    events.append((0, 0, b"\xFF\x51\x03" + microseconds.to_bytes(3, "big")))
    events.append((0, 0, b"\xFF\x58\x04\x04\x02\x18\x08"))

    # Separate channels for the acid-style lead, pad, bass, and synth stabs.
    add_program(events, 0, SYNTH_LEAD)
    add_program(events, 1, WARM_PAD)
    add_program(events, 2, SYNTH_BASS)
    add_program(events, 3, SYNTH_STAB)

    beat = TICKS_PER_BEAT
    bar = beat * 4
    sixteenth = beat // 4

    tonic = rng.choice((36, 38, 40, 41, 43, 45, 47))
    minor = rng.random() < 0.8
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
        (0, 1, 2, 3),  # intro, groove, breakdown, peak
        (0, 1, 1, 3),
        (0, 2, 1, 3),
    )
    section_order = []
    while len(section_order) < (bars + 3) // 4:
        section_order.extend(rng.choice(arrangements))

    bass_patterns = (
        (0, 3, 6, 8, 11, 14),
        (0, 2, 4, 7, 8, 10, 12, 15),
        (0, 4, 6, 8, 12, 14),
        (0, 2, 6, 8, 10, 14),
    )

    for bar_index in range(bars):
        bar_start = bar_index * bar
        section = section_order[bar_index // 4]
        degree = progression[bar_index % 4]
        chord_root = tonic + scale[degree]
        chord = triads[degree]

        # Slowly opening synth brightness through each arrangement section.
        brightness = (42, 66, 52, 104)[section] + rng.randint(-5, 5)
        add_controller(events, 0, 74, brightness, bar_start)
        add_controller(events, 2, 74, brightness, bar_start)

        # Long atmospheric chord, with short offbeat stabs for movement.
        if section in (0, 2):
            pad_duration = bar - 40
            pad_velocity = 58 if section == 0 else 48
            for interval in chord:
                add_note(
                    events,
                    bar_start,
                    pad_duration,
                    chord_root + interval + 24,
                    pad_velocity,
                    channel=1,
                )

        stab_steps = (6, 14) if section in (1, 3) else (14,) if section == 0 else ()
        for step in stab_steps:
            for interval in chord:
                add_note(
                    events,
                    bar_start + step * sixteenth,
                    sixteenth,
                    chord_root + interval + 24,
                    rng.randint(70, 94),
                    channel=3,
                )

        # Pulsing acid-style bass line with a per-track rhythmic motif.
        bass_steps = rng.choice(bass_patterns)
        for note_index, step in enumerate(bass_steps):
            interval = rng.choice((0, 0, 0, 3, 7, 10, 12))
            pitch = chord_root + interval
            duration = sixteenth * (2 if step % 4 == 0 else 1)
            velocity = 112 if note_index % 2 == 0 else rng.randint(78, 102)
            add_note(
                events,
                bar_start + step * sixteenth,
                duration,
                pitch,
                velocity,
                channel=2,
            )

        # Short evolving motif; sparse in the breakdown and busier at the peak.
        if section == 3:
            lead_steps = tuple(range(0, 16, 2))
        elif section == 1:
            lead_steps = (0, 3, 6, 8, 11, 14)
        elif section == 2:
            lead_steps = (0, 8)
        else:
            lead_steps = (0, 8) if bar_index % 4 == 0 else ()

        for step in lead_steps:
            if step % 4 == 0:
                interval = rng.choice(chord)
            else:
                interval = rng.choice(scale)
            pitch = tonic + interval + rng.choice((24, 36))
            add_note(
                events,
                bar_start + step * sixteenth,
                sixteenth * 2,
                pitch,
                rng.randint(72, 106),
                channel=0,
            )

        # Four-on-the-floor kick anchors the groove; breakdowns pull it back.
        if section == 2:
            kick_steps = (0, 8)
        elif section == 0 and bar_index % 4 == 0:
            kick_steps = (0, 8)
        else:
            kick_steps = (0, 4, 8, 12)

        for step in kick_steps:
            add_note(
                events,
                bar_start + step * sixteenth,
                90,
                36,
                118 if section == 3 else 108,
                channel=9,
            )

        # Clap/snare on beats 2 and 4; half-time snare in the breakdown.
        snare_steps = (8,) if section == 2 else (4, 12)
        for step in snare_steps:
            start = bar_start + step * sixteenth
            add_note(events, start, 70, 39, 100, channel=9)
            if section in (1, 3):
                add_note(events, start, 70, 38, 78, channel=9)

        # Closed hats keep time; open hats hit the classic offbeat pulse.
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
                rng.randint(52, 84),
                channel=9,
            )

        if section in (1, 3):
            for step in (2, 6, 10, 14):
                add_note(
                    events,
                    bar_start + step * sixteenth,
                    100,
                    46,
                    86,
                    channel=9,
                )

        if section == 3 and bar_index % 4 == 0:
            add_note(events, bar_start, 180, 49, 104, channel=9)
            for step in (4, 12):
                add_note(
                    events,
                    bar_start + step * sixteenth,
                    70,
                    51,
                    82,
                    channel=9,
                )

    return midi_track(events)


def save_midi(path, bpm, bars, seed):
    track = generate_techno(bpm, bars, seed)
    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS_PER_BEAT)

    # Exclusive creation protects earlier output files from being replaced.
    with path.open("xb") as output:
        output.write(header + track)


def main():
    parser = argparse.ArgumentParser(
        description="Generate techno MIDI with Python's standard library."
    )
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--bpm", type=int, default=128)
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
            path = args.output / f"techno_{index:06d}.mid"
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
