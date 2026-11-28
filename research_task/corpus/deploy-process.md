# Deploy process

Production deploys run from the main branch through the release pipeline.

1. The pipeline builds the image and runs the test suite.
2. The new version goes to 10 percent of traffic for 15 minutes.
3. If the error rate stays under 1 percent, the rest of the traffic moves over.

Deploys are blocked on Fridays after 15:00 and during declared incidents. A rollback is the same pipeline pointed at the previous image tag and takes about five minutes.
