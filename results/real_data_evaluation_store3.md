# FreshTrack model on real data (Corporacion Favorita, Kaggle)

Run: 2026-11-30T02:57:16+00:00

## Data

- Source: https://www.kaggle.com/competitions/store-sales-time-series-forecasting/data
- File: `train.csv`, 3,000,888 rows, SHA-256 `99a1b7f4241821df10fa71f23abdd71c634f71f901e3cab1400c0f0c583f862c`
- Subset: store 3 (Quito), families DAIRY, BREAD/BAKERY, PRODUCE, EGGS, MEATS, POULTRY, SEAFOOD, DELI
- Period: 2014-01-01 to 2017-08-15, 10,584 rows, 0.63% zero-sales rows (store closed)
- Subset file: `..\backend\data\real\favorita_store3_perishables.csv`, SHA-256 `6d608a02d959b8cc335909093a13d4dcabb650bfe02e94c003b9f621ce93462a`

## Hold-out test (data the model never saw during training)

Train 2014-01-29 to 2017-06-16 (9,880 rows); test 2017-06-17 to 2017-08-15 (480 rows).

| Forecast | MAE | RMSE | WAPE (%) |
| --- | --- | --- | --- |
| Naive: same day last week | 179.64 | 369.369 | 9.81 |
| 7-day moving average | 311.732 | 619.529 | 17.02 |
| FreshTrack model, promotions and holidays known | 147.46 | 285.241 | 8.05 |
| FreshTrack model as served (promotions and holidays unknown) | 141.731 | 283.64 | 7.74 |

Error on the training rows themselves: WAPE 9.17% (test WAPE 8.05%).

## Per family (as served)

| Family | WAPE (%) |
| --- | --- |
| PRODUCE | 6.68 |
| DAIRY | 6.98 |
| BREAD/BAKERY | 8.05 |
| EGGS | 8.74 |
| POULTRY | 10.04 |
| MEATS | 11.13 |
| DELI | 12.5 |
| SEAFOOD | 31.23 |

## Rolling backtest (model retrained before each test window)

| Test window | Model WAPE (%) | Naive WAPE (%) | 7-day MA WAPE (%) |
| --- | --- | --- | --- |
| 2017-04-26 to 2017-05-23 | 11.63 | 16.43 | 21.02 |
| 2017-05-24 to 2017-06-20 | 12.09 | 14.59 | 18.58 |
| 2017-06-21 to 2017-07-18 | 7.56 | 10.12 | 19.7 |
| 2017-07-19 to 2017-08-15 | 7.52 | 8.3 | 14.43 |
