# Security

Please report security problems privately to **contact@springedge.com**, not in a public issue. We reply within a few working days.

- The Postman environment in this repository has no API key. Keep your filled-in environment private, and never share an exported environment or collection that holds your key.
- Keep the API key on your server: never in a website's or app's own code.
- Check the `X-Hub-Signature-256` header on every WhatsApp webhook before trusting it.
