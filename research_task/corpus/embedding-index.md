# Embedding index

The search feature uses a vector index built from the help centre articles.

- Articles are split by heading, then into chunks of about 800 tokens with 100 tokens of overlap.
- Each chunk stores the article ID, the heading path and the article version.
- The index is rebuilt in full every Sunday night. Edits during the week are added by an hourly incremental job.

When the embedding model changes, the whole index is rebuilt. Vectors from two different models are never mixed in one index.
