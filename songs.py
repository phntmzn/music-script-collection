# chord_generator.py

from midiutil import MIDIFile
from pathlib import Path

OUTPUT = Path("output")
OUTPUT.mkdir(exist_ok=True)

BPM = 100

# Chord database
chords = {
    "F#m":    [54, 57, 61],
    "F#m7":   [54, 57, 61, 64],
    "Bm7":    [59, 62, 66, 69],
    "Dmaj7":  [62, 66, 69, 73],
    "D":      [62, 66, 69],
    "Gmaj7":  [55, 59, 62, 66],
    "G":      [55, 59, 62],
    "A":      [57, 61, 64],
    "Am7":    [57, 60, 64, 67],
    "Cmaj7":  [60, 64, 67, 71],
    "Emaj7":  [64, 68, 71, 75],
    "C#m":    [61, 64, 68],
    "F#":     [54, 58, 61],
    "F#sus4": [54, 59, 61],
}

progressions = [
    ["F#m", "F#m7", "Bm7", "Dmaj7"],
    ["D", "Dmaj7", "Gmaj7", "G", "A"],
    ["D", "Dmaj7", "Gmaj7", "G", "A"],
    ["Am7", "Bm7", "Cmaj7", "Emaj7"],
    ["Bm7", "C#m", "F#m", "F#sus4"],
]

def generate(progression, filename, bpm=100):
    midi = MIDIFile(1)
    midi.addTempo(0, 0, bpm)

    bar_length = 4

    for bar, chord_name in enumerate(progression):
        notes = chords[chord_name]

        for note in notes:
            midi.addNote(
                0,
                0,
                note,
                bar * bar_length,
                bar_length,
                90
            )

    with open(OUTPUT / filename, "wb") as file:
        midi.writeFile(file)


for i, progression in enumerate(progressions, 1):
    generate(
        progression,
        f"progression_{i:03}.mid",
        BPM
    )

print("MIDI files generated:", len(progressions))
