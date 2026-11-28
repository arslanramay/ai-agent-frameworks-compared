# Log retention

Application logs go to the central log store.

- Hot storage, searchable in the log viewer: 30 days.
- Cold storage, compressed in the archive bucket: 365 days from the day the log line was written.
- After 365 days logs are deleted for good. There is no further backup.

Logs that contain personal data are masked at the collector before they are stored, so the retention period applies to the masked version.

To pull archived logs back into the viewer, open a restore request. A restore usually takes a few hours.
