"""Round 127: what the baby sees matches what it read about.

  1. the simulated picture of a word follows its description (red round, yellow long ...)
  2. object colour and shape are features (camera pictures go through the same retina)
  3. a red round thing is guessed as the word whose picture it saw red and round
Uses a temporary memory file; no network (sample pictures only).
"""
import pathlib
import random
import tempfile

import baby
import vision

assert baby.HAS_VISION, "vision module not loaded"
red_round = vision.see("무엇", description="빨갛고 둥근 것")
assert "hue_red" in red_round and "shape_round" in red_round, red_round
assert "hue_yellow" in vision.see("바나나", description="노랗고 길쭉한 과일") 
assert "shape_long" in vision.see("바나나", description="노랗고 길쭉한 과일")
assert "hue_blue" in vision.see("바다", description="파랗고 넓은 물")
print("pictures follow descriptions ok", flush=True)

with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    baby.set_setting("world", "computer")
    baby.set_setting("internet", False)
    random.seed(3)
    b = baby.Baby()
    for i, (word, text) in enumerate([("사과", "빨갛고 둥근 과일."), ("바나나", "노랗고 길쭉한 과일."),
                                       ("바다", "파랗고 넓은 물."), ("잎", "초록 잎.")]):
        b.read_pages[word] = {"text": text, "source": "sim:test", "times": 1, "first_tick": i}
        b._look_and_listen(word, i)
    r = b.sense("vision", red_round)
    print("red round thing ->", r["say"], r["guess"], flush=True)
    assert r["guess"] and r["guess"][0][0] == "사과", r
    y = b.sense("vision", vision.see("무엇2", description="노랗고 길쭉한 것"))
    assert y["guess"][0][0] == "바나나", y
    assert b.looks_like("사과") and b.looks_like("사과")[0][0] != "사과"
print("ROUND127_SENSES_OK", flush=True)
