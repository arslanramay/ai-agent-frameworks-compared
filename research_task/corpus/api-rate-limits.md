# Public API rate limits

Each API key may send 600 requests per minute. Bursts of up to 100 requests in one second are allowed as long as the minute total stays under the limit.

Requests over the limit get HTTP 429 with a `Retry-After` header in seconds. Clients should wait at least that long and add some random delay before trying again.

Enterprise keys can ask for a higher limit through their account manager.
