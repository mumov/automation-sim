# Negotiated wages and underemployment

**Status:** draft

**Date:** 2026-12-15

## Why

Workers sell hours. A failed negotiation leaves hours unworked and gives
participants evidence for the next round. This draft would replace the
roster and automatic wage adjustment in [Labor and worker pops](worker-pops.md).
The live simulation still uses those rules.

## How it works

### Hours and benefits

Each occupation in each region has a weekly capacity based on participating
workers. There is no separate membership decision to join or quit a roster.
A pop can work any fraction of its available hours. Losing work alone
does not change occupation.

Use the existing [needs baskets](consumer-goods.md) and measure wellbeing
through fulfilment. Keep the same needs for all worker occupations within
a region. Savings provide security during negotiation. This experiment
leaves changing aspirations, retirement funded from savings and worker
investment income for later.

Each worked hour earns the agreed wage. Each unworked hour, including
an unsuccessful offer, is eligible for underemployment benefit. A pop
can leave some or all eligible hours unclaimed. The maximum entitlement
is the benefit rate times unworked hours. Only claimed hours enter the
[government](government.md) payment request. Basic income requires no
claim against time.

For example, 30 hours worked out of 100 at $4 benefit per unworked hour
gives a maximum entitlement of $280. Claiming 20 hours requests $80 and
leaves 50 hours unclaimed. Unclaimed hours can include work the pop
wanted but could not sell. Keep hours offered and hours sold observable
so voluntary reductions in work can be distinguished from failed offers.

### One distribution of offers per side

For the same unit of work, sellers have a minimum acceptable wage and buyers
a maximum acceptable cost. Each side submits hours at a distribution of
prices once per week. The distribution is the offer. Its entries represent
shares of hours, so a few price points can represent a large population.
Individual variation is represented by the distribution. A mistaken
shared belief can move the whole distribution. Even after successful
sales a small share of hours tests higher asks, so a pop can discover
better terms without risking all its income.

For a matched pair, a bid at or above the ask pays their midpoint. A lower
bid buys no hours from that ask this round. Other asks can still trade.
There are no counteroffers within the round.

### Feedback from the market

Each side knows how many of its hours traded at each of its own price
points and the proceeds or costs of those trades. No additional interval
estimating the other side's price is required. Private limits stay private.

For example, of 100 hours offered, 20 at $130 sell for $135 each and
80 at $150 remain unsold. The seller observes a 20% fill and $2,700
in wages. A $135 average applies only to hours sold.

Closer distributions can overlap and produce trades that reveal prices.
If two distributions miss entirely, there is no settlement price to learn
from. A near miss and a wide miss can then look identical. An unsuccessful
participant can adjust next week's distribution without being told which
price would have succeeded. This is a proposed simplification for review.

### Concessions and learning

Participants remember what they believe they can obtain across weeks.
They can open at that price even with empty reserves. After rejection,
distinguish the change in the next offer from the revision to that belief.

With enough savings and essentials to wait, a worker can adjust the ask
at the pace of learning. As reserves run down, the worker can concede
faster and become quicker to revise the belief itself. An urgent concession
can still outpace learning. Taking one low wage need not reset next week's
belief to that wage. Repeated evidence can change the belief over time.

For example, three pops can start with the same distribution around $150.
After identical disappointing sales, a pop with little food or savings
can shift more hours toward lower asks than a secure one. A buyer facing
costly delays can similarly shift demand toward higher bids. Moving the
weight of offers changes behaviour without a separate tactical price.
The shape and size of these shifts remain open.

## Invariants

- Worked, claimed and unclaimed hours exhaust capacity without overlap.
- Unclaimed hours generate no benefit request.
- Only compatible offers trade. Each matched pair settles at its midpoint.
- Financial pressure can accelerate concessions without forcing disclosure
  of private reserves or acceptance below the seller's minimum.

Draft examples are in `tests/features/negotiated_wages.feature`.

## Open questions

- Should leisure share the existing luxury budget after comfort, or start
  competing with comfort once basic and everyday needs are met? How should
  freely chosen time contribute to wellbeing?
- What does claiming cost in time or effort? Can workers claim against hours
  they chose never to offer? How do they trade off earning and claiming?
- With zero trades, is it enough to know that offers failed, or should
  the market also distinguish a narrow miss from a wide one? How do we
  distinguish a rejected offer from the absence of a counterparty?
- How do reserves change the two adjustment rates? How much weight does
  each side give an exceptional trade compared with repeated evidence?
- How are competing bids paired, and how are offers revised after success?
  What determines the employer's patience and the worker's cost of working?
- Do we pool pay and use the existing within-pop income spread for hardship?
  The current [households](population.md) distinguish people on and off the
  roster. The same number of unsold hours can imply different hardship
  depending on who lost them.
- How do unworked hours determine retraining eligibility? How do we initialise
  offers from 2026 data and replace roster-based employment indicators?
- How do bids interact with minimum wages, taxes and machine placement?
  An alternative already operating at capacity cannot replace further hours.
