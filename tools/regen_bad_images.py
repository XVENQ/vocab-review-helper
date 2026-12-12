# 批量重画 20 张坏图：每词定制 prompt（绑定例句场景），逐词调 regen_word_image.py
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REGEN = os.path.join(HERE, "regen_word_image.py")
VENV = r"C:\Users\xuenc\Desktop\wokBuddy\outputs\短文配图工厂\.venv\Scripts\python.exe"
STYLE = "Children's picture book illustration, soft watercolor style: "
NOTEXT = " no text, no letters, no writing."

JOBS = [
    ("additional", "A student sitting at an exam desk with a paper test, turning over a large hourglass on the desk to show extra time granted, looking relieved and focused, warm classroom light."),
    ("achievement", "A mountaineer standing triumphantly on the snowy peak of a great mountain, arms raised holding a flag, clouds below the summit, golden sunrise light, sense of great accomplishment."),
    ("actual", "A customer at a restaurant table looking surprised at a long paper bill, a small simple meal on the plate, the waiter standing beside looking awkward, the bill being twice the size of the meal."),
    ("ahead", "A driver in a car approaching a road with construction barriers and orange cones ahead, pointing toward a detour road turning left, clear view of the blocked road ahead."),
    ("basic", "A kind teacher sitting beside a young child at a wooden desk, teaching the child to read an open book and write letters with a pencil, cozy classroom, warm light."),
    ("basis", "A person standing in front of a wall calendar every morning, marking a check on each day, routine daily habit concept, sunrise through window, simple and calm."),
    ("code", "A person's hands entering a six-digit combination code on a metal safe dial lock, close-up of the safe door slightly open showing gold inside, tense focused mood."),
    ("fortunately", "After a car crash on a road, a driver sitting safely in the car with seat belt fastened, airbag deployed, looking relieved and thankful, ambulance light in background."),
    ("fulfill", "An encouraging teacher standing with a student who is proudly holding up a completed science project, books and a small telescope around, bright inspiring classroom."),
    ("fulfillment", "A young volunteer happily helping an elderly person carry groceries up stairs, both smiling warmly, sunset light on a quiet street, genuine contentment."),
    ("immature", "A teenager telling a silly joke making a goofy face, while younger kids around sit with flat unimpressed expressions, not laughing, living room scene."),
    ("incident", "A quiet border post at dusk with a watchtower, a soldier looking through binoculars toward distant smoke on the horizon, tense atmosphere, dramatic sky."),
    ("moist", "Close-up of hands gently touching dark garden soil in a flower pot, a small watering can beside, tiny green sprouts, dew drops on the soil surface."),
    ("personal", "A person sitting at a cafe covering their phone screen with one hand so a curious neighbor cannot see it, protective body language, cozy interior."),
    ("severe", "Dry cracked earth under a harsh sun, empty water buckets, people standing in line waiting for water from a small well, dust and heat, desperate drought scene."),
    ("stability", "A large balanced scale with grocery bags on both sides hanging level, a hand steadying it, market background, calm and even balance concept."),
    ("stable", "A wooden table with only three legs tilting on a stone floor, a glass on top sliding toward the edge about to fall, unstable wobble motion lines."),
    ("undergo", "Engineers in hard hats carefully inspecting the steel structure of a large bridge with measuring tools and checklists, safety inspection scene, clear blue sky."),
    ("unjustified", "A student holding up a perfectly correct test paper with a proud smile, while a stern teacher points an accusing finger at them unfairly, other students looking confused."),
    ("up-to-date", "A tourist standing in front of a city map board checking a smartphone for current museum prices, historic buildings in background, travel guidebook in hand."),
]

done = 0
for word, prompt in JOBS:
    full = STYLE + prompt + NOTEXT
    print("=== %s ===" % word)
    r = subprocess.run([VENV, REGEN, word, full], capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    print(out.strip()[-120:])
    if "已覆盖" in out:
        done += 1
print("批量重画完成: %d / %d" % (done, len(JOBS)))
