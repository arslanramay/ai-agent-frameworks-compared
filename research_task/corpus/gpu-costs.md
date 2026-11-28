# GPU node costs

We run model training and batch embedding jobs on a pool of single-GPU nodes.

## Prices we pay

| Pricing | Cost per node per hour |
|---|---|
| On-demand | $1.84 |
| Spot | $0.61 |

Spot nodes can be reclaimed with two minutes of notice, so only jobs that checkpoint at least every ten minutes may use them.

## Budget rule

The monthly GPU budget is $4,000. When the forecast for the month goes above 80 percent of that, new on-demand nodes need approval from the platform lead.
