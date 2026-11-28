# Metrics retention

Service metrics are scraped every 10 seconds.

- Raw 10-second samples are kept for 15 days.
- After that they are downsampled to 5-minute averages, and the downsampled series are kept for 400 days.

Dashboards that look further back than 15 days switch to the downsampled series automatically, so short spikes disappear from older graphs. If you need the raw shape of an incident, export the panel within 15 days.
