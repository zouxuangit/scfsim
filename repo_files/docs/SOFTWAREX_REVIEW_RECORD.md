# Scope of the financial specification and verification evidence

## Version and review documentation

This record accompanies the SoftwareX manuscript revision and refers to the
v0.17.0 financial specification at commit
[`c9707b339a8fccf6811763a49a212397f3d0d832`](https://github.com/zouxuangit/scfsim/tree/c9707b339a8fccf6811763a49a212397f3d0d832)
and its [financial specification](https://github.com/zouxuangit/scfsim/blob/c9707b339a8fccf6811763a49a212397f3d0d832/docs/FINANCIAL_SPEC.md).
The historical README contains review references whose reviewer role, scope,
date, and resulting changes remain unverified in the archived evidence
available for this revision. The manuscript revision bases its verification
claims on the versioned specification and the checks below.

## Changes in the research materials

- The paired experiment wrapper fixes the exogenous draws by period and firm
  and selects seed nominations before simulation.
- The two-buyer fixture compares manual ledger balances with engine output
  under a loan and a non-recourse purchase. It checks claim allocation,
  collection, settlement and write-offs within the pooled receivables
  specification.
- The deterministic coupling test checks simultaneous operating and financial
  mechanisms with the runtime accounting and economic checks enabled.
- A second locked Linux environment re-runs the original and revised results.
  See the [reproduction instructions](SOFTWAREX_REVISION.md).

The historical release and its specification remain identifiable by their
original tag, commit and DOI. The revision provides an additional executable
record of the scope and evidence used in the manuscript.
