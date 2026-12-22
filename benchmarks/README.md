# Extraction benchmark

This benchmark evaluates the configured model against synthetic invoices with manually authored ground-truth values. It contains:

- a standard selectable-text invoice with GST, an advance payment, and balance due;
- a two-column invoice with a third-party payment processor in the footer;
- an image-only scanned invoice, so the vision/PDF path is actually exercised.

Run it after configuring the model endpoint and credentials in `.env`:

```bash
python benchmarks/run_benchmark.py
```

The script compares requested fields with ground truth using exact text matching plus conservative normalization for whitespace, case, currency symbols, and numeric formatting. It writes `benchmark-results.json` to the project root; that generated report is intentionally not part of source control.

These are deliberately small synthetic fixtures, not a statistically meaningful evaluation set. Before claiming production accuracy, add a larger set of representative invoices with independently verified expected values, including multiple languages, scans, multi-page documents, credits, partial payments, and different tax regimes. Do not add real customer invoices or sensitive data to a public repository.
