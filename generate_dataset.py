"""Generate a clearly labelled SAMPLE dataset: dataset/reviews.csv

This is a small synthetic starter dataset for learning and demonstration.
For real-world accuracy, replace it with a public dataset (for example
Amazon or Yelp reviews) that has a 'review_text' and a 'sentiment' column.
"""

import itertools
import random
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = BASE_DIR / "dataset" / "reviews.csv"

random.seed(42)

POSITIVE = [
    "This product is amazing and I really love its quality.",
    "Excellent value for the money, highly recommended.",
    "The quality exceeded my expectations.",
    "Fast delivery and the packaging was perfect.",
    "I am extremely happy with this purchase.",
    "Works perfectly and looks fantastic.",
    "Customer service was friendly and solved my issue quickly.",
    "Best purchase I have made this year.",
    "Very comfortable and easy to use.",
    "The battery lasts all day and charges quickly.",
    "Great design, sturdy build, and simple setup.",
    "I would definitely buy this again.",
    "Absolutely brilliant, it does exactly what it promises.",
    "The colors are vibrant and the material feels premium.",
    "Superb performance and very reliable.",
    "My family loves it and we use it every day.",
    "Delighted with the service, everything was smooth.",
    "The sound quality is outstanding.",
    "Worth every penny, I could not be happier.",
    "Setup took five minutes and it has worked flawlessly since.",
    "Lovely product, great finish and very durable.",
    "The staff were helpful and polite.",
    "It arrived early and in perfect condition.",
    "Impressive features at such an affordable price.",
    "Smooth, fast, and a joy to use.",
    "A fantastic gift, the recipient was thrilled.",
    "Really satisfied, it fits perfectly and feels great.",
    "The app is intuitive and runs without any problems.",
    "Top notch quality, I recommend it to everyone.",
    "Wonderful experience from order to delivery.",
    "The food was delicious and the portions were generous.",
    "Amazing screen, bright and sharp.",
    "Easy to clean and looks brand new after months.",
    "Five stars, it is exactly what I needed.",
    "Great product and the seller was very responsive.",
    "I love how lightweight and stylish it is.",
]

NEGATIVE = [
    "The product is very disappointing and I regret buying it.",
    "Terrible quality, it broke after two days.",
    "Waste of money, I would not recommend it to anyone.",
    "The delivery was late and the box was damaged.",
    "Customer support was rude and never solved my problem.",
    "It stopped working after a week.",
    "Very poor build, the material feels cheap.",
    "The battery drains within a few hours.",
    "I am extremely unhappy with this purchase.",
    "Does not work as advertised, completely misleading.",
    "The app keeps crashing and is very slow.",
    "Awful experience, I want a refund.",
    "The size was wrong and returning it was a nightmare.",
    "Horrible smell and the colors faded after one wash.",
    "Overpriced for such low quality.",
    "The screen cracked easily and the sound is dreadful.",
    "I received a defective item and nobody replied to my emails.",
    "Not worth the price, very frustrating to use.",
    "The food was cold and the service was slow.",
    "Worst purchase ever, avoid this seller.",
    "It is noisy, flimsy, and constantly overheats.",
    "Setup was confusing and the instructions are useless.",
    "The product looks nothing like the pictures.",
    "Bad packaging, missing parts, and no apology.",
    "Very uncomfortable and it hurt my hands.",
    "The software is buggy and freezes all the time.",
    "I am disappointed, it is not as good as the reviews said.",
    "Cheap plastic that snapped on the first use.",
    "They charged me twice and ignored my complaint.",
    "Do not buy this, it is a total scam.",
    "Poor performance and the fan is extremely loud.",
    "The zipper broke immediately, so annoying.",
    "Not good at all, I expected much better.",
    "The service was unacceptable and the staff were unhelpful.",
    "It never connected properly and kept disconnecting.",
    "Dreadful quality and a complete letdown.",
]

NEUTRAL = [
    "The product arrived yesterday and it is available in three colors.",
    "I ordered this on Monday and it came in a brown box.",
    "The package contains the device, a charger, and a manual.",
    "It weighs about two kilograms and is made of plastic.",
    "The item is the same as the one shown on the website.",
    "It has a ten inch screen and two USB ports.",
    "I bought it for my office and it is on my desk now.",
    "The warranty period is one year according to the box.",
    "Delivery took four days.",
    "The instructions are included in English and Spanish.",
    "It comes in small, medium, and large sizes.",
    "The store is located near the main station.",
    "I have used it a few times so far.",
    "The device connects through Bluetooth and Wi-Fi.",
    "It is black with a silver logo on the front.",
    "The price is the same as at other stores.",
    "I will update this review after more use.",
    "The charger is sold separately.",
    "The seller shipped it from another city.",
    "It runs on two AA batteries.",
    "The box was opened and the item was inside.",
    "There is nothing special about it, it is average.",
    "It does the job, nothing more and nothing less.",
    "Some features are useful and some are not.",
    "The product is okay, neither good nor bad.",
    "It is about the size of a paperback book.",
    "I received an email with the tracking number.",
    "The menu has vegetarian and non vegetarian options.",
    "The manual explains the setup in six steps.",
    "It was an ordinary purchase and works as described.",
    "The color is slightly different from the photo but acceptable.",
    "Average quality for the price, as expected.",
    "The item was delivered to the front desk.",
    "It is a standard model with basic features.",
    "The app is available for Android and iOS.",
    "Mixed feelings, some parts are fine and others could be better.",
]

HELD_OUT_PER_CLASS = 6   # sentences used ONLY for the test set
TRAIN_PAIRS_PER_CLASS = 120


def build_rows(pool, label):
    """Create train rows and test rows for one sentiment class."""
    pool = pool[:]
    random.shuffle(pool)
    held_out = pool[:HELD_OUT_PER_CLASS]
    train_pool = pool[HELD_OUT_PER_CLASS:]

    rows = []

    # Training: every single sentence + random two-sentence combinations
    for sentence in train_pool:
        rows.append((sentence, label, "train"))
    pairs = list(itertools.permutations(train_pool, 2))
    random.shuffle(pairs)
    for first, second in pairs[:TRAIN_PAIRS_PER_CLASS]:
        rows.append((f"{first} {second}", label, "train"))

    # Testing: sentences the model never sees during training
    for sentence in held_out:
        rows.append((sentence, label, "test"))
    for first, second in itertools.combinations(held_out, 2):
        rows.append((f"{first} {second}", label, "test"))

    return rows


def main():
    rows = []
    rows += build_rows(POSITIVE, "Positive")
    rows += build_rows(NEGATIVE, "Negative")
    rows += build_rows(NEUTRAL, "Neutral")

    df = pd.DataFrame(rows, columns=["review_text", "sentiment", "split"])
    df = df.drop_duplicates(subset="review_text")
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_PATH, index=False)

    print(f"Dataset saved to: {OUTPUT_PATH}")
    print(f"Total rows: {len(df)}")
    print(df.groupby(["split", "sentiment"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
