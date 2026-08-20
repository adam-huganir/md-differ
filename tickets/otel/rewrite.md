## State

The reader uses OpenTelemetry instrumentation. No exporter endpoint is configured, so the code registers no span processor. The reader creates spans and then drops them. The code default and the chart default both leave the endpoint empty. The chart omits the environment variable when the value is unset.

Production is unconfirmed. Production Helm values live in the separate deployments repository, which was not available for this check. The endpoint may be set there. The first task is to find out.

The current state has no runtime cost. With no processor registered, span creation is cheap. Nothing is queued and nothing is sent. The question is only whether we can see inside a slow read.

## Reason to decide

When a read is slow, no trace shows where the time went. The instrumentation that would answer that question exists. Auto- instrumentation covers HTTP client calls, so a trace shows every service round trip that a document makes. That granularity answers questions about per-page work.

## Span volume

Enabling the exporter is a one-line values change. For a large scanned document, the reader would emit several thousand spans per read, one span per HTTP call. Size the collector for that load before you enable the exporter everywhere. Sampling is one answer. Enabling the exporter in one environment first is another. I did not find this volume figure recorded anywhere.

## Data available without a collector

Read this before you decide. It may answer some of the questions on its own.

1. Every successful read writes a timing perspective onto the document. The record holds per-stage totals: overall, document creation, primary tokenizer, and one entry for each enrichment perspective. The segments API returns this record today for any document already read.
2. Earlier descriptions of the `per_page` values in that record were wrong. The values are not measured per page. Each value is a stage total divided by the page count, which is an arithmetic average and not a distribution. The database holds no per-page timing data. The only per-page signal is the HTTP spans, which the reader does not export today.
3. The reader writes the timing perspective only on the success path. A read that crashes or requeues leaves no record.
4. Console span export runs without a collector. Use it for a single reproduction to debug one read.

## Steps

1. Check the production values for the exporter endpoint. Record the answer on this ticket. This step is mandatory.
2. If the endpoint is unset, decide whether to enable it. Cover span volume for large documents and sampling in that decision.
3. Decide whether to write the timing perspective on the failure path too. This step is optional and separate from steps 1 and 2.

Unassigned.
