# Power BI formulas (DAX measures)

A **measure** is a formula that Power BI works out again each time you click a filter. **DAX** is the language it is written in.

To make one by hand: right-click the `_Measures` table, choose **New measure**, paste the whole block, press Enter, then set the format shown.

## 1 Volume

### Total Complaints

How many complaints are in the current selection.

```dax
Total Complaints = COUNTROWS(Complaints)
```

Format: `#,0`

### Share of Complaints %

This group's share of everything currently selected.

```dax
Share of Complaints % = DIVIDE([Total Complaints], CALCULATE([Total Complaints], ALLSELECTED()))
```

Format: `0.0%`

### Complaints Previous Month

The same measure, one month earlier.

```dax
Complaints Previous Month = CALCULATE([Total Complaints], DATEADD('Date'[Date], -1, MONTH))
```

Format: `#,0`

### Change vs Previous Month %

Careful: the archive holds fewer texts for July, so a July fall is not a real trend.

```dax
Change vs Previous Month % =
VAR LastMonth = [Complaints Previous Month]
RETURN
    IF(NOT ISBLANK(LastMonth), DIVIDE([Total Complaints] - LastMonth, LastMonth))
```

Format: `+0.0%;-0.0%;0.0%`

### 7-Day Average

Average per day over the last 7 days. Smooths out weekends.

```dax
7-Day Average =
VAR LastDay = MAX('Date'[Date])
VAR FirstDay = CALCULATE(MIN(Complaints[Received Date]), ALL(Complaints))
VAR FinalDay = CALCULATE(MAX(Complaints[Received Date]), ALL(Complaints))
RETURN
    IF(
        LastDay >= FirstDay + 6 && LastDay <= FinalDay,
        DIVIDE(CALCULATE([Total Complaints], DATESINPERIOD('Date'[Date], LastDay, -7, DAY)), 7)
    )
```

Format: `#,0.0`

### Complaints Sent to Company

Counts by the day sent, using the inactive date link.

```dax
Complaints Sent to Company = CALCULATE([Total Complaints], USERELATIONSHIP(Complaints[Sent Date], 'Date'[Date]))
```

Format: `#,0`

## 2 Service

### Late Replies

Complaints the company did not answer in time.

```dax
Late Replies = CALCULATE([Total Complaints], Complaints[Is Late] = 1)
```

Format: `#,0`

### Late Reply %

Late replies divided by all complaints.

```dax
Late Reply % = DIVIDE([Late Replies] + 0, [Total Complaints])
```

Format: `0.0%`

### Late vs Overall (points)

How far this company is above or below everyone, in percentage points.

```dax
Late vs Overall (points) =
VAR Overall = CALCULATE([Late Reply %], ALL(Company))
RETURN
    IF(NOT ISBLANK([Late Reply %]), ([Late Reply %] - Overall) * 100)
```

Format: `+0.0;-0.0;0.0`

### Average Days to Reach Company

Days between receiving a complaint and sending it on.

```dax
Average Days to Reach Company = AVERAGE(Complaints[Days To Send])
```

Format: `0.0`

## 3 Outcome

### Money Back Cases

Complaints closed with monetary relief.

```dax
Money Back Cases = CALCULATE([Total Complaints], Complaints[Is Money Back] = 1)
```

Format: `#,0`

### Money Back %

Share of complaints closed with monetary relief.

```dax
Money Back % = DIVIDE([Money Back Cases] + 0, [Total Complaints])
```

Format: `0.0%`

## 4 Ranking

### Company Rank

1 means the most complaints in the current selection.

```dax
Company Rank = IF(HASONEVALUE(Company[Company]) && NOT ISBLANK([Total Complaints]), RANKX(ALLSELECTED(Company[Company]), [Total Complaints], , DESC, Skip))
```

Format: `0`

### Top 10 Company Complaints

Blank outside the top 10, so a chart shows only ten companies.

```dax
Top 10 Company Complaints = IF([Company Rank] <= 10, [Total Complaints])
```

Format: `#,0`

### Late Reply % (30+)

Hides companies with fewer than 30 complaints, where one case could swing the result.

```dax
Late Reply % (30+) = IF([Total Complaints] >= 30, [Late Reply %])
```

Format: `0.0%`

### Money Back % (30+)

The same 30-complaint rule for money back.

```dax
Money Back % (30+) = IF([Total Complaints] >= 30, [Money Back %])
```

Format: `0.0%`

## 5 Text

### Copied Text %

Share of complaints whose exact text appears more than once.

```dax
Copied Text % = DIVIDE(CALCULATE([Total Complaints], Complaints[Is Copied Text] = 1) + 0, [Total Complaints])
```

Format: `0.0%`

### Average Text Length

Average number of characters.

```dax
Average Text Length = AVERAGE(Complaints[Text Length])
```

Format: `#,0`

### Share Within Group %

Share of products inside one customer group, so that groups of different size can be compared.

```dax
Share Within Group % = DIVIDE([Total Complaints], CALCULATE([Total Complaints], ALLSELECTED(Product)))
```

Format: `0.0%`

## 6 AI

### High Urgency Complaints

Complaints the rules marked as high urgency. Not checked by a human yet.

```dax
High Urgency Complaints = CALCULATE([Total Complaints], Complaints[AI Urgency] = "High") + 0
```

Format: `#,0`

### High Urgency %

Share marked as high urgency.

```dax
High Urgency % = DIVIDE([High Urgency Complaints], [Total Complaints])
```

Format: `0.0%`

### Spike Count

Number of spike alerts.

```dax
Spike Count = COUNTROWS('Spike Alerts') + 0
```

Format: `#,0`

## 7 Operations

### Drafts Waiting

Drafts that still need a human decision.

```dax
Drafts Waiting = CALCULATE(COUNTROWS('Reply Drafts'), 'Reply Drafts'[Status] = "pending") + 0
```

Format: `#,0`

### Approval Rate %

Approved drafts divided by all decided drafts.

```dax
Approval Rate % = DIVIDE(CALCULATE(COUNTROWS('Reply Drafts'), 'Reply Drafts'[Status] = "approved"), CALCULATE(COUNTROWS('Reply Drafts'), 'Reply Drafts'[Status] IN {"approved", "rejected"}))
```

Format: `0.0%`

### AI Cost (INR)

Money spent on paid AI calls.

```dax
AI Cost (INR) = SUM('AI Calls'[Cost INR]) + 0
```

Format: `₹#,0.00`

### AI Error %

Share of AI calls that failed.

```dax
AI Error % = DIVIDE(SUM('AI Calls'[Is Error]), COUNTROWS('AI Calls'))
```

Format: `0.0%`
