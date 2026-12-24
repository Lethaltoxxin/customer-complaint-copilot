"""How often does the search find the right policy?

Run:  python -m copilot.rag.check_search           (made-up questions, takes seconds)
      python -m copilot.rag.check_search --real    (also 2,000 real complaints, takes about a minute)

The questions below are MADE UP and were written by hand for this demo. The set is small, and the
same project wrote the policies, so that score shows that the search works, not how it does on real
mail. For real complaints, "right" means: the policy covers the topic that the consumer's own form
answers point to. That is a rule, not a person's judgement (see copilot/ai/taxonomy.py).
"""
import argparse
import random

from copilot.config import RANDOM_SEED
from copilot.rag.search import load_policies, search

# (what a customer might write, the policy that should be found; None = no policy fits)
# FIRST_SET was used while improving the search, so its score is a little flattering.
FIRST_SET = [
    ("Someone pretending to be from my bank talked me into sending them my savings", "POL-01"),
    ("There are three payments on my card that I never made and I think I was hacked", "POL-01"),
    ("I bought shoes online from a seller that turned out to be fake", "POL-01"),
    ("The sofa I ordered never came and the store will not answer me", "POL-02"),
    ("A gym keeps billing me after I cancelled my membership", "POL-02"),
    ("The restaurant charged my card two times for the same dinner", "POL-02"),
    ("A collection agency wants money for a phone contract I never had", "POL-03"),
    ("I paid this bill two years ago and they still say I owe it", "POL-03"),
    ("They refuse to show me any proof that this debt belongs to me", "POL-03"),
    ("The collector phones me ten times a day, even at work", "POL-04"),
    ("They told my sister about what I owe and shouted at me", "POL-04"),
    ("A man on the phone threatened to have me arrested if I did not pay", "POL-04"),
    ("My credit report shows a late payment that is not correct", "POL-05"),
    ("The bureau says it checked the account but the wrong balance is still listed", "POL-05"),
    ("My score dropped because the same loan is on my file twice", "POL-05"),
    ("I am locked out of online banking and nobody can let me back in", "POL-06"),
    ("They shut my checking account without warning and kept my balance", "POL-06"),
    ("My paycheck deposit has been on hold for two weeks", "POL-06"),
    ("I was hit with four overdraft fees in one day", "POL-07"),
    ("My interest rate went up and nobody told me why", "POL-07"),
    ("The zero percent offer ended early and I was charged interest", "POL-07"),
    ("My mortgage company did not apply my payment and says I am late", "POL-08"),
    ("My escrow changed and my monthly payment jumped", "POL-08"),
    ("I asked for the payoff amount on my car loan and got no answer", "POL-08"),
    ("My application for a credit card was turned down with no reason", "POL-09"),
    ("I have been waiting a month for a decision on my refinance", "POL-09"),
    ("Somebody used my social security details to open a card in my name", "POL-10"),
    ("After a data breach I found accounts that I did not open", "POL-10"),
    ("I sent a payment on an app to the wrong person", "POL-11"),
    ("My wire transfer was sent last week and never arrived", "POL-11"),
    ("The gift card I bought had no money on it", "POL-11"),
    ("I lost my job and I cannot afford the payments this month", "POL-12"),
    ("I have been ill and I am behind, is there a payment plan", "POL-12"),
    ("I waited on the phone for two hours and was passed between departments", "POL-13"),
    ("The staff at the branch were unhelpful and nobody ever called me back", "POL-13"),
    ("What time does the football match start tonight", None),
    ("Please send me a recipe for tomato soup", None),
    ("asdf qwerty zxcv", None),
    ("The weather in the mountains was lovely", None),
    ("", None),
]

# FRESH_SET was written before its first score was seen, and nothing was changed to suit it.
FRESH_SET = [
    ("A caller said he was from the fraud department and emptied my account", "POL-01"),
    ("I do not recognise these unauthorized transactions on my debit card", "POL-01"),
    ("The airline cancelled my flight and I still see the purchase on my statement", "POL-02"),
    ("The laptop arrived broken and the merchant will not take it back", "POL-02"),
    ("I never had an account with this company but they say I owe them money", "POL-03"),
    ("The debt collector uses bad language and calls my employer", "POL-04"),
    ("They keep sending me text messages every day after I asked them to stop", "POL-04"),
    ("The credit bureau did not correct inaccurate information after my dispute", "POL-05"),
    ("My account is frozen and I cannot get to my funds to pay rent", "POL-06"),
    ("I was charged a late fee even though I paid on time", "POL-07"),
    ("They added a monthly fee that nobody mentioned when I signed up", "POL-07"),
    ("My student loan was moved to a new servicer and my payments vanished", "POL-08"),
    ("I was denied a personal loan although my income is good", "POL-09"),
    ("A thief took out a loan in my name, I have a police report", "POL-10"),
    ("My crypto wallet transfer is still pending after ten days", "POL-11"),
    ("I am facing foreclosure after losing my job, please help me", "POL-12"),
    ("I asked for a supervisor and was put on hold for an hour", "POL-13"),
    ("How do I grow tomatoes on a balcony", None),
    ("Can you tell me who won the election in 1950", None),
    ("My cat is sleeping on the sofa", None),
]


def hit_rate(questions: list, top_k: int = 3) -> tuple[int, int, int, int, list[str]]:
    """Return right finds, questions with a policy, right 'nothing fits', questions without one, misses."""
    found = quiet = 0
    misses = []
    for text, wanted in questions:
        ids = [hit.policy_id for hit in search(text, top_k=top_k)]
        if wanted in ids:
            found += 1
        elif wanted is None and not ids:
            quiet += 1
        else:
            misses.append(f"wanted {wanted}, got {ids}: {text}")
    with_policy = sum(wanted is not None for _, wanted in questions)
    return found, with_policy, quiet, len(questions) - with_policy, misses


def real_hit_rate(complaints, guessed_topics, top_k: int) -> float:
    """The share of complaints where a policy about the right topic is among the best top_k."""
    topics_of = {policy.policy_id: policy.topics for policy in load_policies()}
    found = sum(any(item.topic in topics_of[hit.policy_id] for hit in search(item.text, topic=guess, top_k=top_k))
                for item, guess in zip(complaints, guessed_topics))
    return found / len(complaints)


def check_real(size: int = 2_000) -> None:
    from copilot.ai.data import make_complaint
    from copilot.ai.train import load_model
    from copilot.load import read_sample

    rows = random.Random(RANDOM_SEED).sample(read_sample(), size)
    complaints = [make_complaint(row) for row in rows]
    guesses = load_model()[0].predict([item.text for item in complaints])   # the hint the real system uses
    for top_k in (1, 3):
        print(f"{size:,} real complaints, right policy in the top {top_k}: "
              f"{real_hit_rate(complaints, guesses, top_k):.0%}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the policy search.")
    parser.add_argument("--real", action="store_true", help="also measure 2,000 real complaints")
    options = parser.parse_args()
    print("Made-up questions, no topic hint given.")
    for name, questions in (("First set", FIRST_SET), ("Fresh set", FRESH_SET)):
        for top_k in (1, 3):
            found, with_policy, quiet, without, misses = hit_rate(questions, top_k)
            print(f"{name}, right policy in the top {top_k}: {found} of {with_policy} ({found / with_policy:.0%})")
        print(f"{name}, correctly found nothing: {quiet} of {without}")
        print("".join(f"  - {miss}\n" for miss in misses), end="")
    if options.real:
        check_real()


if __name__ == "__main__":
    main()
