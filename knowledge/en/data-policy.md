# Data policy (demo)

> This English version is provided for convenience. In case of any discrepancy, the Polish version prevails.

## What data we collect

Account email address, listing content, photo metadata (the object key in storage) and technical logs identified by request_id.

## Storage

Listing data is stored in PostgreSQL. Photo files are kept outside the database, on the server's disk or in S3-compatible object storage, depending on the deployment. Passwords are hashed (bcrypt).

## Retention

In the demo environment, data may be wiped when the Docker volumes are reset. Do not use real personal data or real customer VINs.

## AI

Copilot requests may be sent to the Anthropic Claude API if an API key is configured. Without a key, a stub/offline mode runs for demonstration purposes.
