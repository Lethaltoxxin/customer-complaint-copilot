"""The 10 topics, and how a complaint's form answers are turned into a SILVER topic.

Silver label = made by a rule from what the consumer picked on the CFPB form.
It is not a human label and not the truth: people pick wrong boxes, and one
complaint can be about two things. Only human_label holds real human decisions.
"""

TOPICS = {
    "fraud_or_scam": "Someone else used or opened an account, or a scammer tricked the person.",
    "billing_or_purchase_dispute": "A charge, purchase or transfer the person made or knows is wrong or disputed.",
    "debt_not_owed": "A collector wants a debt that is not theirs, is already paid, or has the wrong amount.",
    "debt_collection_conduct": "How a collector behaves: calls, threats, missing notices or missing proof of the debt.",
    "credit_report_error": "Wrong information on a credit report, misuse of the report, or a poor investigation of it.",
    "account_access_or_management": "Using, reaching or closing an account, a card, a wallet or the money in it.",
    "fees_or_interest": "Unexpected, unfair or wrong fees or interest.",
    "payment_or_loan_servicing": "Paying or managing an existing loan: payments, hardship, payoff, repossession.",
    "application_or_approval": "Applying for, being refused, or closing the deal on a new account, card or loan.",
    "other": "Anything else: advertising, rewards, unclear terms, general customer service.",
}
URGENCIES = ("low", "medium", "high")

# Step 1: the main box on the form ("issue") decides the topic.
ISSUES = {
    "fraud_or_scam": [
        "Fraud or scam", "Unauthorized transactions or other transaction problem",
        "Unauthorized withdrawals or charges", "Received a loan you didn't apply for",
    ],
    "billing_or_purchase_dispute": [
        "Problem with a purchase shown on your statement", "Problem with a purchase or transfer",
        "Problem with a lender or other company charging your account", "Other transaction problem",
        "Wrong amount charged or received", "Can't stop withdrawals from your bank account",
        "Money was taken from your bank account on the wrong day or for the wrong amount",
        "Didn't provide services promised", "Incorrect exchange rate",
    ],
    "debt_not_owed": ["Attempts to collect debt not owed"],
    "debt_collection_conduct": [
        "Communication tactics", "Electronic communications", "False statements or representation",
        "Written notification about debt", "Took or threatened to take negative or legal action",
        "Threatened to contact someone or share information improperly",
    ],
    "credit_report_error": [
        "Incorrect information on your report", "Improper use of your report",
        "Problem with a company's investigation into an existing problem",
        "Problem with a company's investigation into an existing issue",
        "Unable to get your credit report or credit score", "Problem with fraud alerts or security freezes",
    ],
    "account_access_or_management": [
        "Managing an account", "Closing an account", "Closing your account",
        "Managing, opening, or closing your mobile wallet account",
        "Trouble accessing funds in your mobile or digital wallet", "Money was not available when promised",
        "Trouble using the card", "Trouble using your card", "Problem getting a card or closing an account",
        "Problem adding money", "Overdraft, savings, or rewards features", "Credit limit changed",
    ],
    "fees_or_interest": [
        "Fees or interest", "Charged fees or interest you didn't expect", "Charged upfront or unexpected fees",
        "Unexpected or other fees", "Unexpected fees", "Problem caused by your funds being low",
        "Problem with overdraft",
    ],
    "payment_or_loan_servicing": [
        "Problem when making payments", "Dealing with your lender or servicer", "Managing the loan or lease",
        "Trouble during payment process", "Struggling to pay mortgage", "Struggling to pay your bill",
        "Struggling to pay your loan", "Struggling to repay your loan", "Issues with repayment",
        "Problems at the end of the loan or lease", "Problem with the payoff process at the end of the loan",
        "Loan payment wasn't credited to your account", "Can't contact lender or servicer", "Repossession",
        "Vehicle was repossessed or sold the vehicle", "Vehicle was damaged or destroyed the vehicle",
        "Issue with income share agreement",
    ],
    "application_or_approval": [
        "Applying for a mortgage or refinancing an existing mortgage", "Closing on a mortgage",
        "Getting a credit card", "Getting a line of credit", "Getting a loan", "Getting a loan or lease",
        "Getting the loan", "Opening an account", "Problems receiving the advance",
        "Was approved for a loan, but didn't receive the money", "Was approved for a loan, but didn't receive money",
    ],
    "other": [
        "Advertising", "Advertising and marketing, including promotional offers",
        "Confusing or misleading advertising or marketing", "Confusing or missing disclosures",
        "Other features, terms, or problems", "Other service problem", "Problem with customer service",
        "Problem with additional add-on products or services", "Problem with cash advance",
        "Credit monitoring or identity theft protection services", "Lost or stolen money order",
        "Identity theft protection or other monitoring services", "Issue where my lender is my school",
    ],
}

# Step 2: these second boxes ("sub-issue") are clearer than the main box, so they win.
SUB_ISSUES = {
    "fraud_or_scam": [
        "Transaction was not authorized", "Card was charged for something you did not purchase with the card",
        "Charged for a purchase or transfer you did not make with the card",
        "Card opened without my consent or knowledge", "Loan opened without my consent or knowledge",
        "Account opened without my consent or knowledge",
    ],
    "debt_not_owed": ["Attempted to collect wrong amount"],
    "debt_collection_conduct": ["Keep getting calls about your loan"],
    "account_access_or_management": ["Problem getting a working replacement card"],
    "fees_or_interest": [
        "Fee problem", "Problem with fees or penalties", "Fees charged for closing account", "Fees charged",
        "Interest rate", "Problem with fees charged", "Problem with the interest rate",
        "Don't agree with the fees charged", "Termination fees or other problem when ending the lease early",
        "Excess mileage, damage, or wear fees, or other problem after the lease is finished",
        "Issues with fees connected to the loan",
    ],
    "application_or_approval": ["Credit card company won't increase or decrease your credit limit"],
    "other": [
        "Didn't receive terms that were advertised", "Confusing or missing disclosures",
        "Confusing or misleading advertising or marketing", "Confusing or misleading advertising",
        "Problem with additional products or services purchased with the loan",
        "Problem with additional add-on products or services purchased with the loan",
    ],
}

# Step 3: only for a main box we have never seen: guess from the product.
PRODUCTS = {
    "Credit reporting or other personal consumer reports": "credit_report_error",
    "Debt collection": "debt_collection_conduct",
    "Mortgage": "payment_or_loan_servicing",
    "Student loan": "payment_or_loan_servicing",
    "Vehicle loan or lease": "payment_or_loan_servicing",
}

ISSUE_TO_TOPIC = {name: topic for topic, names in ISSUES.items() for name in names}
SUB_ISSUE_TO_TOPIC = {name: topic for topic, names in SUB_ISSUES.items() for name in names}


def silver_topic(product: str, issue: str, sub_issue: str) -> str:
    """Return the silver topic for one complaint's form answers."""
    if sub_issue in SUB_ISSUE_TO_TOPIC:
        return SUB_ISSUE_TO_TOPIC[sub_issue]
    return ISSUE_TO_TOPIC.get(issue) or PRODUCTS.get(product, "other")
