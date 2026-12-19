# Human-only work

**Status:** live
**Date:** 2026-12-12

## Why
Every kind of work in the model could eventually be done entirely by machines, so a fully automated world had no human jobs left at all. In reality some work stays human because people pay for a human: hand-made luxury goods, and part of in-person service. Two new worker pops give human employment a real end state, and they tie workers' fortunes to who can afford to buy that work: owners' luxury spending pays artisans, everyone's spending on services and health care pays service workers.

## How it works

### Model
1. **Machine capability per machine pop.** Machines are already shown as one pop per worker pop they stand in for (`agentic_<pop>`, `robotic_<pop>`, feature [worker-pops](worker-pops.md)). The ceiling of their capability curve can now be set per pop in `data/tech.yaml`:
   ```yaml
   robots:
     phi_max: 1.0              # default for physical work
     phi_max_by_pop:
       service_workers: 0.8    # 20% of service work stays human
       artisans: 0.0           # no robotic artisans
   ```
   `phi_w[r, j] = phi_max_by_pop[j] / phi_max × logistic(...)` for the machine type of pop `j`; pops not listed use `phi_max`. Agents get the same optional map. Machines take at most `phi_w × demand` of each work, as today, so the rest is always done by people.
2. **Service workers** (`service_workers`, sell `service_work`, `kind: physical`). Everyone who serves customers in health care and services: nurses, carers, shop and hospitality staff, and for now also doctors, teachers and lawyers. Robots can do up to 80% of it, on the robot timeline.
   - Recipes: **medical centre** `knowledge_work 0.05, manual_work 0.05, service_work 0.45`; **service hub** `knowledge_work 0.05, manual_work 0.05, service_work 0.50` (labour totals unchanged; knowledge work is administration, manual work is janitors and repairs). Non-labour inputs as in feature [consumer-goods](consumer-goods.md).
3. **Artisans** (`artisans`, sell `artisan_work`, `kind: physical`, robots `phi_max` 0). Craft work in luxury goods: `artisan_work 0.35` of the luxury goods recipe (replacing the stand-in manual work).
4. **2026 sizes and wages** (`data/pops.yaml`), derived per region from today's pops so the 2026 economy barely moves:
   - **Service workers:** the part of each region's knowledge and manual workers whose work moves into `service_work` (59–66% of knowledge work and 27–32% of manual work, by region). Their `output_per_worker` is the cost-preserving blend of the wages they bring. Knowledge and manual workers' shares shrink by what moved. Service workers are then 29–43% of non-owner people (North America 43%), and 28% of them come from knowledge workers worldwide.
   - **Artisans:** 2026 luxury goods demand × 0.35 ÷ the manual wage, taken out of manual workers: 0.4–4.7% of non-owner people (North America 1.7%, Europe 4.7%, where luxury production concentrates). Wage = manual workers' `output_per_worker` (craft workers earn about what skilled manual workers earn); it rises with scarcity from there.
   - The derivation is a one-off script, `tools/derive_human_only_pops.py`, run against the data before the split; its output is copied into `data/pops.yaml` and the shares are data afterwards.
5. **Retraining:** both pops enter at the white-collar rate, `retrain_in: 0.003`. They grow through the existing switching rule as machines take other work and their wages hold up.
6. Every new pop gets entries in `households.savings`, `income_tax` and `needs.class_multiplier` (feature worker-pops requires them): service workers get the headcount blend of the pops they come from (savings 0.05, income tax 0.17), artisans those of manual workers (0.04, 0.15); class multiplier 1.

### Data / parameters
- `data/tech.yaml`: `phi_max_by_pop` for robots (and optionally agents).
- `data/pops.yaml`: two new worker pops; adjusted shares of knowledge and manual workers.
- `data/goods.yaml`: labour goods `service_work`, `artisan_work`.
- `data/buildings.yaml`: medical centre, service hub and luxury goods recipes.
- `data/levers.yaml`: income tax keys for the new pops.

### Indicators / API / dashboard
- The generic worker-pop indicators (`workers.<pop>`, `wage.<work>`, `machine_share.<work>`, `capability.<work>`, …) cover the new pops automatically.
- Pops tab shows `robotic_service_workers`; no machine pop for artisans while their cap is 0.

## Invariants
- `machine_share.service_work ≤ 0.8` and `machine_share.artisan_work = 0` in every region and week; a pop with `phi_max_by_pop = 0` never has machines placed on its work, also in the 2026 calibration (`tests/test_human_only_work.py`).
- Without ceilings every capability equals its uncapped curve (`tests/test_human_only_work.py`); checked when built: with no ceilings set, a 700-week run was bit-identical to the code before.
- Knowledge, manual, service and artisan workers (plus researchers) add up to all non-owner people; the 2026 start keeps the same workforce (7.11 billion) and about the same GDP.

## Open questions
- **Doctors, teachers, lawyers as their own pops** (mental work agents can take early); service workers would shrink to hands-on service work.
- **Agents doing some service work** (call centres, advice): agents and robots competing for one kind of work, each with its own cap.
