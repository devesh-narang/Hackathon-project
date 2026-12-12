# Adaption credit log

Every estimate and every credit-spending call, newest last.
Written by ml/adaption_client.py.

| When (IST) | Step | Call | Kind | Credits | Available | Notes |
|---|---|---|---|---|---|---|
| 2026-12-11 21:36 | templates pilot | `datasets.invent` | estimate | 20.00 | 1,250.00 | 200 rows; domains personal_finance, corporate_business; no duration given |
| 2026-12-11 21:39 | templates pilot | `datasets.invent` | spend | 20.00 | 1,250.00 | dataset 3117f122-2bd5-4610-a5d2-f30cdc671899; key dpdp-templates-pilot-v1 |
| 2026-12-11 22:08 | templates main | `datasets.invent` | estimate | 90.00 | 1,230.00 | 900 rows; info only, not approved |
| 2026-12-11 22:08 | what-if | `datasets.invent` | estimate | 2,000.00 | 1,230.00 | 20,000 rows; info only, over budget |
| 2026-12-11 22:39 | templates main | `datasets.invent` | estimate | 90.00 | 1,230.00 | 900 rows; domains personal_finance, corporate_business; no duration given |
| 2026-12-11 22:40 | templates main | `datasets.invent` | spend | 90.00 | 1,230.00 | dataset db057f42-1b42-4991-8f85-8910e014caf2; key dpdp-templates-main-v1 |
| 2026-12-11 22:43 | templates hindi | `datasets.invent` | estimate | 60.00 | 1,140.00 | 600 rows; domains corporate_business, personal_finance, technology; no duration given |
| 2026-12-11 22:44 | templates hindi | `datasets.invent` | spend | 60.00 | 1,140.00 | dataset 2aee6a65-7a46-4365-8d16-ceb4279cd2bd; key dpdp-templates-hindi-v1 |
| 2026-12-11 22:45 | upload dpdp-shield-train-probe | `datasets.upload_file(raw)` | spend | 0.00 | 1,080.00 | dataset 30d7327c-c2a6-4e45-b25e-6a9e908a6959; 1568 rows; charge = balance before minus after |
| 2026-12-11 22:45 | train dpdp-shield-train-probe | `autoscientist.create` | estimate | — | 1,080.00 | no estimate exists in the SDK; settings shown for approval |
| 2026-12-11 22:46 | train dpdp-shield-train-probe | `autoscientist.create` | spend | — | 1,080.00 | run a6388092-dde4-465a-b251-6281d61198e3; key dpdp-sft-probe-v1; charge shows later in the balance |
| 2026-12-11 23:05 | train dpdp-shield-train-probe | `autoscientist (result)` | result | 0.00 | 1,080.00 | run a6388092 succeeded in 18 min; 1/1 iterations; best_win_rate 0.3967 (target 0.70); balance unchanged so far |
| 2026-12-11 23:36 | upload dpdp-shield-train-v1 | `datasets.upload_file(raw)` | spend | 0.00 | 1,080.00 | dataset ebfe2e7a-0829-44fd-814d-8d903a6b5676; 12979 rows; charge = balance before minus after |
| 2026-12-11 23:41 | train dpdp-shield-train-v1 | `autoscientist.create` | estimate | — | 1,080.00 | no estimate exists in the SDK; settings shown for approval |
| 2026-12-12 00:03 | train dpdp-shield-train-v1 | `autoscientist.create` | spend | — | 1,080.00 | run f26a608d-a2f3-49da-a71b-9210e4345953; key dpdp-sft-v1; charge shows later in the balance |
| 2026-12-12 01:34 | templates v2 (proposed) | `datasets.invent` | estimate | 300.00 | 1,080.00 | 3,000 rows, targeted at hard cases; info only, not approved |
| 2026-12-12 01:36 | templates hard | `datasets.invent` | spend | 300.00 | 1,080.00 | dataset 2fea347c-0b59-43ec-a2b2-90002faac7f1; key dpdp-templates-hard-v1 |
| 2026-12-12 01:48 | train dpdp-shield-train-v1 | `autoscientist (result)` | result | 0.00 | 780.00 | run f26a608d succeeded in 105 min; 3/3 iterations; best_win_rate 0.5497; balance change from training: 0 so far |
| 2026-12-12 06:02 | templates hard | `datasets.invent (status)` | result | 0.00 | 780.00 | dataset 2fea347c still running at 06:05 IST with no run_id after 4.5 h (earlier jobs started within 1 min); 300 credits already deducted; not resubmitted |
| 2026-12-12 08:00 | upload dpdp-shield-train-v2 | `datasets.upload_file(raw)` | spend | 0.00 | 780.00 | dataset 9903d1b6-d4da-4c1b-8d1c-0e511b4bfdf1; 35176 rows; charge = balance before minus after |
| 2026-12-12 08:01 | train dpdp-shield-train-v2 | `autoscientist.create` | estimate | — | 780.00 | no estimate exists in the SDK; settings shown for approval |
| 2026-12-12 08:01 | train dpdp-shield-train-v2 | `autoscientist.create` | spend | — | 780.00 | run 4e0cb67d-5ba7-4f75-a809-e75c12472bf1; key dpdp-sft-v2; charge shows later in the balance |
| 2026-12-12 07:55 | templates hard | `datasets.invent (status)` | result | 0.00 | 780.00 | dataset 2fea347c finally succeeded (started late on Adaption's side): 3000 rows, 2793 valid templates; no extra charge |
| 2026-12-12 11:25 | train dpdp-shield-train-v2 | `autoscientist.get` + balance | result | 0.00 | 780.00 | run 4e0cb67d succeeded in 66 min, win rate 56.7%; no charge. Eval: rules + v2 leak 4.3% vs v1 2.4%, so v1 stays live |
