## What this is

The reader is instrumented with OpenTelemetry, but with no exporter endpoint configured no span processor is registered at all — spans are created and dropped. Both the code default and the chart default leave the endpoint empty, and the chart omits the environment variable entirely when it is unset.

This may not be true in production. Production Helm values live in the separate deployments repository, which was not available when this was checked, and the endpoint may well be set there. The first task is simply to find out.

There is no runtime cost to the current state — with no processor registered, span creation is cheap and nothing is queued or shipped. This is purely about whether we can see inside a slow read.

## Why it is worth deciding rather than leaving

When a read is slow, there is currently no trace view of where the time went. The instrumentation that would answer it exists and is reasonably thorough: HTTP client calls are auto-instrumented, so a trace would show every service round trip a document makes, which is exactly the granularity needed for questions about per-page work.

## Volume consideration nobody appears to have written down

Enabling this is a one-line values change, but for a large scanned document it would emit several thousand spans per read — one per HTTP call. That is a real collector-capacity question and should be sized before flipping it on globally. Sampling, or enabling it per-environment first, are both reasonable answers.

## What already exists without any collector

Worth knowing before deciding, because it may be sufficient for some questions:

* Every successful read writes a timing perspective onto the document, carrying per-stage totals: overall, document creation, primary tokenizer, and one entry per enrichment perspective. This is queryable through the segments API today for any document already read.
* Correction worth recording, because it has been described otherwise: the per_page values in that record are not measured per page. They are each stage total divided by page count — an arithmetic average, not a distribution. There is no per-page timing data in the database. The only genuine per-page signal is the HTTP spans, which are the thing not currently exported.
* The timing perspective is written only on the success path, so crashed or requeued reads leave no record — which is unfortunate, since those are often the interesting ones.
* Console span export can be switched on for a single reproduction without a collector, which covers a lot of debugging need.

## Suggested steps

1. Check the production values for the exporter endpoint and record the answer here.
2. If it is off, decide whether to enable it — with a view on span volume for large documents, and possibly sampling.
3. Separately worth considering: writing the timing perspective on the failure path too.

Unassigned.
