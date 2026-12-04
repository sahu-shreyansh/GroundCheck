# Technical design

The initial prototype indexed normalized policy sentences for exact lookup. The submitted checker compares each answer sentence with individual policy sentences. For a short policy, this allows the checker to find both supporting and conflicting wording without a retrieval cutoff.

The [CLI](../groundcheck/__main__.py) uses the [reference loader](../groundcheck/reference.py) for document paths and URLs and serializes the result from the public [evaluation function](../groundcheck/checker.py). Both input texts use the same sentence boundaries. Comparison tokens retain numeric values, units, negation, and recognized qualifiers. Evidence comes from the extracted reference text.

The checker retains the first recognized support and contradiction for a claim. When both exist, it reports a conflict with null evidence. It then summarizes the answer by counting supported claims.

The original discussion considered passage retrieval for free-form questions. The submission evaluates supplied answers. The [README](../README.md) describes the implemented rules and their limits.
