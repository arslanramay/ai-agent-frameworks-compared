# Ingestion service

The ingestion service pulls batches from the upload bucket, validates each record against the schema registry and writes accepted rows to the warehouse staging tables.

## Retries and the dead-letter queue

A failed batch is retried 5 times with exponential backoff. The first retry waits 2 seconds, each later retry doubles the wait, and no single wait is longer than 60 seconds. Jitter of up to 20 percent is added so that many workers do not retry at the same moment.

After the fifth failed attempt the batch is moved to the dead-letter queue with the last error attached. Nothing in the dead-letter queue is retried automatically; someone has to inspect it and replay it with the `replay-batch` command.

## Limits

A batch holds at most 5,000 records or 50 MB, whichever comes first. Larger uploads are split before validation.
