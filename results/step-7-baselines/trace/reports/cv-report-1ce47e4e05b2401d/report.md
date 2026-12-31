# Research comparison cv-report-1ce47e4e05b2401d

Generator revision: `9ac991f1168d9060856ea133e01ac59663a6f08d`

## Saved evaluations

### cv-eval-1eeae66240537db3

Source record SHA-256: `86ebeb28d016b5292808c533ddf1e878056ec75a2856f1e689cbd0c97795b87c`

Release: `physical-pilot-v1`; sample IDs SHA-256: `2d979f0b6e0a758d9cb22de4f081d828fa8ef7c795f6657652abb418e04e4aef`

Samples: 106

Confusion (true rows, predicted columns): `[[4004, 34], [0, 2746]]`

Balanced accuracy: 0.99579000

### cv-eval-bebb5eaa592863d1

Source record SHA-256: `1ff8074111d351ef8ca8e9182595334a3320b2be044008608c77e0d0de314ff9`

Release: `physical-pilot-v1`; sample IDs SHA-256: `2d979f0b6e0a758d9cb22de4f081d828fa8ef7c795f6657652abb418e04e4aef`

Samples: 106

Confusion (true rows, predicted columns): `[[4004, 0, 34], [0, 736, 640], [0, 0, 1370]]`

Balanced accuracy: 0.84215457

## Operator conclusion

Development baseline only: the occupancy threshold was chosen on the evaluated validation frames. Colour fails frequently for white pieces on light squares. No physical final test or piece-type score is claimed.
