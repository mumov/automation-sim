# Government

Each region has a government with its own cash and its own [lever](../playing/levers.md) values (the global value unless the region has an override).

## Revenue
- **Income tax** on workers' wages and on owners' profit ([`income_tax`](../playing/levers.md#income_tax)).
- **Automation tax** on agents' and robots' earnings ([`automation_tax`](../playing/levers.md#automation_tax)). Agents are taxed by the **work region** (not the owner's home region), so regions can compete on tax rates and importing regions collect revenue when foreign agents displace local workers ([feature government](../features/government.md)).

## Spending
- **Transfers:** unemployment benefit for unworked time (each jobless worker, and the idle time of the employed, [feature worker-pops](../features/worker-pops.md)) and basic income, both set as a share of the region's **2026 average wage × consumer prices (2026 = 1)** ([feature government](../features/government.md)).
- **R&D funding:** lever × smoothed revenue.
- **Public services:** purchases of services (60%) and health care (40%) in **real units per person**:

    ```
    public purchases (units) = public_spending × 2026 real units per person × population
    ```

    At `public_spending = 1`, each region buys its 2026 real services and health care per person, scaled by current population ([feature government](../features/government.md)). Because public spending no longer absorbs ~90% of every new tax dollar, raising taxes frees budget for transfers instead of automatically expanding services. During the settle-in before 2026, public spending balances the budget after transfers.

## Public services reach people
What the government receives each week is **shared out equally per person** in the region (owners included) the following week. It counts toward each person's needs before they shop: someone who receives 40 credits of health care only buys the rest of their health care need. Provision beyond a person's need is lost. In 2026 public services meet about 40% of people's basic and everyday needs. Indicators: `public_provision_per_person`, `public_share_of_needs` ([decision 23](../design/decisions.md)).

## Balance and debt

The regional and world **Budget** views show actual tax receipts and requested and actual outlays. Market shortages can reduce the services and research that the government receives. Taxes flow into general revenue. The tax rates and spending settings are independent.

Default runs use the [government](../features/government.md) financing rules (`fiscal.enabled: true` in `data/params.yaml`), adding interest, borrowing limits, and reserve lending. Setting `fiscal.enabled: false` restores the legacy signed-cash balance (where negative government cash is reported as debt).

In the trial, regional owners buy bonds with cash above their liquidity buffer. Outstanding bonds and inherited debt count toward a ceiling based on trailing annual nominal GDP. Accrued bond interest and arrears have first claim on available funds. If funding falls short, the simulation reduces planned primary outlays proportionally and reports the reduction. The overall balance includes accrued interest. The cash account reflects payments made. Borrowing, principal repayment, and reserve lending are financing flows outside the overall balance.

After settlement, treasury cash above the working buffer pays down debt. Remaining surplus cash can fund reserve loans to regional owners subject to a limit based on their income. Loan interest received contributes to general revenue. Negative government cash at the end of the settle-in becomes interest-free legacy debt owed to a separate creditor ledger. The ledger records the offset to opening treasury cash and receives repayments of legacy principal.
