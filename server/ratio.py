"""WIP21: one way to write a force ratio in every prompt line.

On Parker's Crossroads (2026-11-22) the prompt gave "ratio 0.60" (FORCE BALANCE, yours / his), "OUTNUMBERED 1.7
to 1" (FORCE BY SECTOR, his / yours), "4.0 to 1" (OBJECTIVE ENCIRCLED, his / yours without saying so) and "1.4 to 1"
(LOCAL ADVANTAGE, yours / his). The model wrote "outnumbered 0.6", "0.6 to 1", "2 to 1" and "1.8 to 1" for the same
balance, sometimes in one answer. Every line now says who leads, with the larger side first ("N to 1", N >= 1).
"""

EVEN = 1.1      # within 10 % either way: even


def ratio_text(ours, theirs, even=EVEN):
    """'you lead 1.6 to 1', 'you are outnumbered 2.3 to 1', 'even (1.0 to 1)' or 'no enemy seen'."""
    ours, theirs = float(ours or 0.0), float(theirs or 0.0)
    if theirs <= 0:
        return "no enemy seen" if ours > 0 else "nobody there"
    if ours <= 0:
        return "you have nobody there"
    r = ours / theirs
    if r >= even:
        return f"you lead {r:.1f} to 1"
    if r <= 1.0 / even:
        return f"you are outnumbered {1.0 / r:.1f} to 1"
    return "even (1.0 to 1)"


def ratio_of(r):
    """The same text from a ratio yours / his (inf when no enemy is seen)."""
    if r is None:
        return "unknown"
    r = float(r)
    if r == float("inf"):
        return "no enemy seen"
    if r <= 0:
        return "you have nobody there"
    return ratio_text(r, 1.0)
