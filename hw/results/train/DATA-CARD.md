# DATA-CARD · VoiceOfCustomer · Track B

Tag: `hw-15b-msa8j5`  
Dataset: `pythainlp/wisesight_sentiment`  
Seed: `2700152016` (derived from the assigned nonce)  
Selection: sorted `random.Random(SEED).sample(...)`; source rows are zero-based.  
Text: first 500 Unicode code points, then trim; only selected train and validation rows are used.

| Split | pos | neu | neg | q | Total |
|---|---:|---:|---:|---:|---:|
| train | 1435 | 4369 | 2004 | 192 | 8000 |
| validation | 140 | 414 | 228 | 18 | 800 |

The `test` split and unselected rows were not read for training or checkpoint selection.
