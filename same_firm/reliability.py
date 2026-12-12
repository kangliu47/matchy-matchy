"""Small-sample Beta-Binomial summaries with no external numerical dependency."""

from math import comb


PRIOR_ALPHA = 2
PRIOR_BETA = 2


def beta_cdf(value, alpha, beta):
    if alpha < 1 or beta < 1 or not isinstance(alpha, int) or not isinstance(beta, int):
        raise ValueError("This exact CDF requires positive integer shape parameters")
    if not 0 <= value <= 1:
        raise ValueError("CDF value must be between zero and one")
    trials = alpha + beta - 1
    return sum(
        comb(trials, successes) * value ** successes * (1 - value) ** (trials - successes)
        for successes in range(alpha, trials + 1)
    )


def beta_quantile(probability, alpha, beta):
    if not 0 <= probability <= 1:
        raise ValueError("Quantile probability must be between zero and one")
    lower, upper = 0.0, 1.0
    for _ in range(64):
        midpoint = (lower + upper) / 2
        if beta_cdf(midpoint, alpha, beta) < probability:
            lower = midpoint
        else:
            upper = midpoint
    return (lower + upper) / 2


def posterior(successes, failures):
    if any(not isinstance(count, int) or count < 0 for count in (successes, failures)):
        raise ValueError("Counts must be nonnegative integers")
    alpha, beta = PRIOR_ALPHA + successes, PRIOR_BETA + failures
    return {
        "prior": {"alpha": PRIOR_ALPHA, "beta": PRIOR_BETA},
        "successes": successes,
        "failures": failures,
        "decisive_anchors": successes + failures,
        "alpha": alpha,
        "beta": beta,
        "mean": alpha / (alpha + beta),
        "credible_interval_95": [beta_quantile(0.025, alpha, beta), beta_quantile(0.975, alpha, beta)],
        "status": "prior only" if successes + failures == 0 else "limited benchmark evidence",
    }
