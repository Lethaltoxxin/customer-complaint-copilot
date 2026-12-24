# Answers to the 20 business questions

Made by `python -m copilot.questions` from a random sample of 20,000 complaints with text, received May to July 2026. The CFPB says its data is not a statistical sample of all customers, so read these as facts about this sample only.

## 1. How big is our data: complaints, companies, products and days covered?

*Every report starts by saying what it is based on.*

| complaints | companies | products | first_day | last_day |
|---|---|---|---|---|
| 20000 | 1107 | 11 | 2026-05-01 | 2026-07-29 |

SQL: [`q01_overview.sql`](../sql/questions/q01_overview.sql)

## 2. How many complaints came in each month, and how did that change?

*Shows workload. CAREFUL: the archive has fewer texts for July, so a July drop is not proof of fewer problems.*

| month_name | complaints | change_from_last_month |
|---|---|---|
| May | 7889 |  |
| June | 7615 | -274 |
| July | 4496 | -3119 |

SQL: [`q02_monthly_volume.sql`](../sql/questions/q02_monthly_volume.sql)

## 3. Which day of the week brings the most complaints on average?

*Helps a manager plan staff.*

| weekday_name | complaints | average_per_day |
|---|---|---|
| Monday | 4082 | 314.0 |
| Tuesday | 4416 | 339.7 |
| Wednesday | 4218 | 324.5 |
| Thursday | 3734 | 311.2 |
| Friday | 1605 | 123.5 |
| Saturday | 352 | 27.1 |
| Sunday | 1593 | 122.5 |

SQL: [`q03_busiest_weekday.sql`](../sql/questions/q03_busiest_weekday.sql)

## 4. Which products get the most complaints, and what share is each?

*Tells managers where to look first.*

| product | complaints | share_percent |
|---|---|---|
| Debt collection | 6132 | 30.7 |
| Checking or savings account | 3766 | 18.8 |
| Credit card | 3471 | 17.4 |
| Money transfer, virtual currency, or money service | 1599 | 8.0 |
| Mortgage | 1338 | 6.7 |
| Vehicle loan or lease | 999 | 5.0 |
| Credit reporting or other personal consumer reports | 858 | 4.3 |
| Payday loan, title loan, personal loan, or advance loan | 760 | 3.8 |
| Student loan | 648 | 3.2 |
| Prepaid card | 246 | 1.2 |
| Debt or credit management | 183 | 0.9 |

SQL: [`q04_product_share.sql`](../sql/questions/q04_product_share.sql)

## 5. Which 10 companies get the most complaints, and how much of the total do they add up to?

*Shows if a few companies cause most of the work. CAREFUL: big companies have more customers.*

| company_name | complaints | running_share_percent |
|---|---|---|
| CAPITAL ONE FINANCIAL CORPORATION | 843 | 4.2 |
| WELLS FARGO & COMPANY | 784 | 8.1 |
| CITIBANK, N.A. | 770 | 12.0 |
| BANK OF AMERICA, NATIONAL ASSOCIATION | 734 | 15.7 |
| Block, Inc. | 722 | 19.3 |
| JPMORGAN CHASE & CO. | 722 | 22.9 |
| TRANSUNION INTERMEDIATE HOLDINGS, INC. | 623 | 26.0 |
| Paypal Holdings, Inc | 555 | 28.8 |
| Experian Information Solutions Inc. | 551 | 31.5 |
| Chime Financial Inc | 544 | 34.2 |

SQL: [`q05_top_companies.sql`](../sql/questions/q05_top_companies.sql)

## 6. What is the number one issue for each product?

*A product team wants its own biggest problem, not the overall one.*

| product | issue | complaints |
|---|---|---|
| Debt collection | Attempts to collect debt not owed | 3005 |
| Checking or savings account | Managing an account | 2167 |
| Credit card | Problem with a purchase shown on your statement | 1172 |
| Mortgage | Trouble during payment process | 678 |
| Money transfer, virtual currency, or money service | Fraud or scam | 501 |
| Credit reporting or other personal consumer reports | Incorrect information on your report | 447 |
| Student loan | Dealing with your lender or servicer | 386 |
| Vehicle loan or lease | Managing the loan or lease | 288 |
| Payday loan, title loan, personal loan, or advance loan | Charged fees or interest you didn't expect | 186 |
| Prepaid card | Problem with a purchase or transfer | 101 |
| Debt or credit management | Confusing or missing disclosures | 56 |

SQL: [`q06_top_issue_per_product.sql`](../sql/questions/q06_top_issue_per_product.sql)

## 7. Which companies reply late most often (at least 30 complaints)?

*Late replies are a service failure. The minimum of 30 stops tiny companies from topping the list by chance.*

| company_name | complaints | late_replies | late_percent |
|---|---|---|---|
| Servicer under contract with Federal Student Aid | 72 | 72 | 100.0 |
| MOHELA | 281 | 222 | 79.0 |
| Imprint Payments, Inc. | 48 | 36 | 75.0 |
| Shellpoint Partners, LLC | 157 | 52 | 33.1 |
| Waypoint Resource Group, LLC | 35 | 11 | 31.4 |
| FinCo Services Inc DBA Current | 55 | 14 | 25.5 |
| Klarna AB | 62 | 4 | 6.5 |
| SYNCHRONY FINANCIAL | 500 | 30 | 6.0 |
| ROBINHOOD MARKETS INC. | 68 | 2 | 2.9 |
| CAINE & WEINER COMPANY, INC. | 109 | 1 | 0.9 |

SQL: [`q07_late_companies.sql`](../sql/questions/q07_late_companies.sql)

## 8. Which products have the highest share of late replies?

*Shows whether lateness is an industry problem and not only a company one.*

| product | complaints | late_percent |
|---|---|---|
| Student loan | 648 | 42.1 |
| Prepaid card | 246 | 9.8 |
| Debt or credit management | 183 | 6.6 |
| Payday loan, title loan, personal loan, or advance loan | 760 | 5.8 |
| Mortgage | 1338 | 5.7 |
| Debt collection | 6132 | 3.7 |
| Credit card | 3471 | 2.2 |
| Money transfer, virtual currency, or money service | 1599 | 1.8 |
| Vehicle loan or lease | 999 | 1.6 |
| Checking or savings account | 3766 | 0.8 |
| Credit reporting or other personal consumer reports | 858 | 0.5 |

SQL: [`q08_late_by_product.sql`](../sql/questions/q08_late_by_product.sql)

## 9. For which products do customers most often get money back?

*Sets fair expectations when we draft replies later.*

| product | complaints | money_back_percent |
|---|---|---|
| Credit card | 3471 | 17.9 |
| Checking or savings account | 3766 | 13.4 |
| Money transfer, virtual currency, or money service | 1599 | 9.6 |
| Prepaid card | 246 | 8.5 |
| Payday loan, title loan, personal loan, or advance loan | 760 | 2.8 |
| Debt or credit management | 183 | 2.7 |
| Vehicle loan or lease | 999 | 2.2 |
| Mortgage | 1338 | 1.6 |
| Debt collection | 6132 | 0.4 |
| Student loan | 648 | 0.2 |
| Credit reporting or other personal consumer reports | 858 | 0.1 |

SQL: [`q09_money_back_by_product.sql`](../sql/questions/q09_money_back_by_product.sql)

## 10. Which companies give money back most often (at least 50 complaints)?

*Shows which companies settle and which only explain.*

| company_name | complaints | money_back_percent |
|---|---|---|
| Atlanticus Services Corporation | 60 | 46.7 |
| Comerica | 57 | 33.3 |
| BANK OF AMERICA, NATIONAL ASSOCIATION | 734 | 32.4 |
| CITIBANK, N.A. | 770 | 29.4 |
| HUNTINGTON NATIONAL BANK, THE | 65 | 23.1 |
| Paypal Holdings, Inc | 555 | 21.4 |
| TD BANK US HOLDING COMPANY | 148 | 20.3 |
| Bread Financial Holdings, Inc. | 158 | 20.3 |
| CITIZENS FINANCIAL GROUP, INC. | 67 | 19.4 |
| M&T BANK CORPORATION | 50 | 16.0 |

SQL: [`q10_money_back_by_company.sql`](../sql/questions/q10_money_back_by_company.sql)

## 11. Which 10 states send the most complaints?

*Useful for regional teams. CAREFUL: these are raw counts, and big states have more people.*

| state | complaints | share_percent |
|---|---|---|
| TX | 2426 | 12.1 |
| CA | 2398 | 12.0 |
| FL | 2065 | 10.3 |
| GA | 1097 | 5.5 |
| NY | 1052 | 5.3 |
| IL | 713 | 3.6 |
| NC | 681 | 3.4 |
| PA | 670 | 3.4 |
| NJ | 657 | 3.3 |
| OH | 582 | 2.9 |

SQL: [`q11_top_states.sql`](../sql/questions/q11_top_states.sql)

## 12. In the 10 biggest states, which product leads and how strongly?

*Shows whether every region has the same main problem.*

| state | top_product | complaints | share_of_state_percent |
|---|---|---|---|
| TX | Debt collection | 1000 | 41.2 |
| CA | Credit card | 574 | 23.9 |
| FL | Debt collection | 658 | 31.9 |
| GA | Debt collection | 424 | 38.7 |
| NY | Checking or savings account | 257 | 24.4 |
| IL | Debt collection | 221 | 31.0 |
| NC | Debt collection | 218 | 32.0 |
| PA | Debt collection | 177 | 26.4 |
| NJ | Debt collection | 202 | 30.7 |
| OH | Debt collection | 193 | 33.2 |

SQL: [`q12_top_product_per_big_state.sql`](../sql/questions/q12_top_product_per_big_state.sql)

## 13. Do servicemembers complain about different products than everyone else?

*This group may need its own help material.*

| product | servicemember_share_percent | everyone_else_share_percent |
|---|---|---|
| Debt collection | 21.5 | 31.7 |
| Checking or savings account | 19.6 | 18.7 |
| Credit card | 18.6 | 17.2 |
| Mortgage | 13.9 | 5.9 |
| Money transfer, virtual currency, or money service | 7.4 | 8.1 |
| Vehicle loan or lease | 7.3 | 4.7 |
| Payday loan, title loan, personal loan, or advance loan | 5.1 | 3.7 |
| Student loan | 3.5 | 3.2 |
| Credit reporting or other personal consumer reports | 1.2 | 4.6 |
| Debt or credit management | 1.0 | 0.9 |
| Prepaid card | 0.9 | 1.3 |

SQL: [`q13_servicemember_products.sql`](../sql/questions/q13_servicemember_products.sql)

## 14. What are the top 5 issues for older Americans, and how common are they for others?

*Helps spot problems, such as scams, that hit older people harder.*

| issue | older_american_complaints | older_american_share_percent | everyone_else_share_percent |
|---|---|---|---|
| Managing an account | 213 | 14.3 | 10.6 |
| Problem with a purchase shown on your statement | 189 | 12.7 | 5.3 |
| Trouble during payment process | 102 | 6.9 | 3.1 |
| Attempts to collect debt not owed | 89 | 6.0 | 15.8 |
| Fees or interest | 64 | 4.3 | 1.9 |

SQL: [`q14_older_american_issues.sql`](../sql/questions/q14_older_american_issues.sql)

## 15. How many days does a complaint wait before it is sent to the company?

*Waiting time is part of the customer's experience.*

| waiting_time | complaints | share_percent |
|---|---|---|
| 1. same day | 18527 | 92.6 |
| 2. 1 to 7 days | 514 | 2.6 |
| 3. 8 to 30 days | 593 | 3.0 |
| 4. more than 30 days | 366 | 1.8 |

SQL: [`q15_days_to_reach_company.sql`](../sql/questions/q15_days_to_reach_company.sql)

## 16. Which products get the longest complaints?

*Longer text takes longer to read, and costs more when an AI reads it in Stage 3.*

| product | complaints | average_characters | longest_characters |
|---|---|---|---|
| Mortgage | 1338 | 2181 | 26657 |
| Vehicle loan or lease | 999 | 1702 | 31980 |
| Student loan | 648 | 1606 | 15809 |
| Credit card | 3471 | 1604 | 29391 |
| Payday loan, title loan, personal loan, or advance loan | 760 | 1515 | 13261 |
| Checking or savings account | 3766 | 1491 | 20088 |
| Money transfer, virtual currency, or money service | 1599 | 1438 | 18755 |
| Prepaid card | 246 | 1307 | 14064 |
| Debt or credit management | 183 | 1294 | 27211 |
| Credit reporting or other personal consumer reports | 858 | 1216 | 22673 |
| Debt collection | 6132 | 1112 | 17927 |

SQL: [`q16_text_length_by_product.sql`](../sql/questions/q16_text_length_by_product.sql)

## 17. Do people who write longer complaints get money back more often?

*Tests a common belief. CAREFUL: a link between two things does not prove that one causes the other.*

| length_group | shortest | longest | complaints | money_back_percent |
|---|---|---|---|---|
| 1 | 42 | 535 | 5000 | 3.5 |
| 2 | 535 | 1067 | 5000 | 7.5 |
| 3 | 1067 | 1839 | 5000 | 8.6 |
| 4 | 1839 | 31980 | 5000 | 8.4 |

SQL: [`q17_length_vs_money_back.sql`](../sql/questions/q17_length_vs_money_back.sql)

## 18. Which issues grew most, as a share of complaints, from May to June?

*An early version of the spike alerts in Stage 3. Shares are used because monthly totals differ.*

| issue | may_share_percent | june_share_percent | change_in_points |
|---|---|---|---|
| Managing an account | 9.89 | 11.39 | 1.50 |
| Took or threatened to take negative or legal action | 2.61 | 4.06 | 1.45 |
| Closing an account | 2.13 | 2.67 | 0.54 |
| Trouble during payment process | 3.02 | 3.52 | 0.50 |
| Problem with a lender or other company charging your account | 2.75 | 3.22 | 0.47 |
| Problem with a purchase or transfer | 0.38 | 0.75 | 0.37 |
| Dealing with your lender or servicer | 1.70 | 2.05 | 0.35 |
| Charged fees or interest you didn't expect | 0.74 | 1.05 | 0.32 |
| Improper use of your report | 1.23 | 1.51 | 0.28 |
| Confusing or missing disclosures | 0.37 | 0.62 | 0.25 |

SQL: [`q18_growing_issues.sql`](../sql/questions/q18_growing_issues.sql)

## 19. How many complaints share exactly the same text with another one, by product?

*Copied template letters can look like a sudden spike, so we must know about them.*

| product | complaints | copied_complaints | copied_percent |
|---|---|---|---|
| Debt collection | 6132 | 1477 | 24.1 |
| Credit reporting or other personal consumer reports | 858 | 370 | 43.1 |
| Credit card | 3471 | 33 | 1.0 |
| Payday loan, title loan, personal loan, or advance loan | 760 | 6 | 0.8 |
| Money transfer, virtual currency, or money service | 1599 | 5 | 0.3 |
| Checking or savings account | 3766 | 4 | 0.1 |
| Vehicle loan or lease | 999 | 3 | 0.3 |
| Debt or credit management | 183 | 2 | 1.1 |
| Mortgage | 1338 | 0 | 0.0 |
| Prepaid card | 246 | 0 | 0.0 |
| Student loan | 648 | 0 | 0.0 |

SQL: [`q19_copied_texts.sql`](../sql/questions/q19_copied_texts.sql)

## 20. How do the 15 biggest companies compare on late replies and money back?

*One table a manager can read in ten seconds. Rank 1 = fewest late replies.*

| company_name | complaints | late_percent | money_back_percent | on_time_rank |
|---|---|---|---|---|
| CAPITAL ONE FINANCIAL CORPORATION | 843 | 0.0 | 9.7 | 1 |
| WELLS FARGO & COMPANY | 784 | 0.0 | 10.6 | 1 |
| CITIBANK, N.A. | 770 | 0.0 | 29.4 | 1 |
| BANK OF AMERICA, NATIONAL ASSOCIATION | 734 | 0.5 | 32.4 | 13 |
| Block, Inc. | 722 | 0.7 | 0.3 | 14 |
| JPMORGAN CHASE & CO. | 722 | 0.0 | 11.6 | 1 |
| TRANSUNION INTERMEDIATE HOLDINGS, INC. | 623 | 0.0 | 0.2 | 1 |
| Paypal Holdings, Inc | 555 | 0.0 | 21.4 | 1 |
| Experian Information Solutions Inc. | 551 | 0.0 | 0.4 | 1 |
| Chime Financial Inc | 544 | 0.0 | 6.3 | 1 |
| SYNCHRONY FINANCIAL | 500 | 6.0 | 14.6 | 15 |
| CL Holdings LLC | 447 | 0.0 | 0.0 | 1 |
| Resurgent Capital Services L.P. | 429 | 0.0 | 0.0 | 1 |
| EQUIFAX, INC. | 403 | 0.0 | 0.0 | 1 |
| ENCORE CAPITAL GROUP INC. | 352 | 0.0 | 0.3 | 1 |

SQL: [`q20_company_scorecard.sql`](../sql/questions/q20_company_scorecard.sql)
