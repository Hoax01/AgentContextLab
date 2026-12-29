# Example evidence

`receiptkit-quantity.json` contains the paired traces for the first quantity trial from the preloaded ReceiptKit experiment. It includes the instruction versions, run configuration, grader output and model actions. Local project paths are redacted.

The baseline passed the fixed hidden checks and the candidate failed. The candidate instructions explicitly changed the negative-quantity policy. This is a controlled demonstration of a changed outcome and does not establish an unintended regression in a real project.

The full experiment had two seeds for each of two tasks. Quantity passed 2/2 under baseline and 0/2 under candidate. The duplicate-SKU task failed in both conditions for both seeds.

`quantity-reduction/` records the later two-seed reducer run. It retained the negative-quantity change and restored the unrelated merge rule. The result is a hypothesis to check on held-out seeds.

To export another reviewed pair, run `python -B export_evidence.py REPORT_JSON --task TASK --trial 0 --output OUTPUT_JSON`. Review all content before sharing. The exporter redacts project paths, and may retain other sensitive text from custom repositories.
